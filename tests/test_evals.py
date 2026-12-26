import json
from dataclasses import replace
from pathlib import Path

import pytest

from superorion_evals.grading import (
    Grade,
    HiddenResult,
    count_web_uses,
    outside_scope,
    parse_jest,
    parse_pytest,
    required_checks,
)
from superorion_evals.metrics import summarize_all
from superorion_evals.quality import measure_quality, quality_report
from superorion_evals.report import build_report
from superorion_evals.runner import OUT_OF_QUOTA, RUN_LIMIT_USD, VARIANTS, plan, run_dirs, run_missing, spent
from superorion_evals.search import Hit, Question, load_questions, summarize_search
from superorion_evals.tasks import Task, load_tasks

ROOT = Path(__file__).parent.parent
TASKS = load_tasks(ROOT)
PILOT = load_tasks(ROOT, ["memory-contagem-abandonada", "marketplace-filtro-vazio"])
GRADE = Grade("r1", "t", "puro", "sonnet", True, "terminou", 3, 0, {"lint": True}, 0.5, 60.0, (), 0)


def finish(
    task: Task, variant: str, output: Path, cost: float | None, number: int = 0, status: str = "terminou"
) -> None:
    folder = output / task.id / f"{variant}-2026-{number}"
    folder.mkdir(parents=True)
    (folder / "resultado.json").write_text(json.dumps({"costUsd": cost, "status": status}))


def test_tasks_do_not_leak_the_hidden_side() -> None:
    assert len(TASKS) == 14
    for task in TASKS:
        text = task.orion_file.read_text()
        assert task.solution not in text and "oculto" not in text
        assert task.hidden_tests


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ("Tests:       2 failed, 1 passed, 3 total", HiddenResult(1, 2)),
        ("\x1b[1mTests:\x1b[22m  \x1b[32m5 passed\x1b[39m, 5 total", HiddenResult(5, 0)),
        ("Tests:       0 total", HiddenResult(0, 1)),
        ("jest: command not found", HiddenResult(0, 1)),
    ],
)
def test_parse_jest(output: str, expected: HiddenResult) -> None:
    assert parse_jest(output) == expected


def test_scope_ignores_docs_and_tests() -> None:
    task = replace(TASKS[0], scope=("src/game/**",))
    changed = ["src/game/a/b.ts", "CHANGELOG.md", "todo.md", "src/x/__tests__/x.test.ts", "package.json"]
    assert outside_scope(changed, task) == ("package.json",)


def test_required_checks_count_inside_a_monorepo() -> None:
    checks = [
        {"script": "lint (mobile/App)", "ok": False},
        {"script": "typecheck", "ok": True},
        {"script": "test (mobile/App)", "ok": False},
    ]
    assert required_checks(checks) == {"lint (mobile/App)": False, "typecheck": True}


def test_web_uses_come_from_the_trace() -> None:
    def trace(*tools: str) -> str:
        spans = [
            {
                "name": "claude_code.tool",
                "attributes": [{"key": "tool_name_safe", "value": {"stringValue": tool}}],
            }
            for tool in tools
        ]
        return json.dumps({"resourceSpans": [{"scopeSpans": [{"spans": spans}]}]})

    assert count_web_uses(trace("Read", "WebFetch", "WebSearch")) == 2
    assert count_web_uses(trace("Read")) == 0
    assert count_web_uses(trace()) is None


def test_cost_per_correct_includes_the_failures() -> None:
    grades = [
        GRADE,
        replace(GRADE, correct=False, cost_usd=1.5),
        replace(GRADE, variant="completo", correct=False),
    ]
    completo, puro = summarize_all(grades)
    assert (puro.correct, puro.runs, puro.cost_per_correct_usd) == (1, 2, 2.0)
    assert completo.cost_per_correct_usd is None


def test_unknown_cost_is_never_added_as_zero() -> None:
    [summary] = summarize_all([GRADE, replace(GRADE, cost_usd=None)])
    assert summary.total_cost_usd is None
    assert "sem dado" in build_report([GRADE, replace(GRADE, cost_usd=None)])


def test_plan_rotates_the_first_variant() -> None:
    order = [variant for _, variant in plan(PILOT)]
    size = len(VARIANTS)
    assert order[:size] == list(VARIANTS)
    assert order[size] == VARIANTS[1]
    assert sorted(order[size:]) == sorted(VARIANTS)


def test_one_variant_can_run_alone() -> None:
    assert plan(PILOT, ("leve",)) == [(task, "leve") for task in PILOT]


def test_runner_stops_before_the_ceiling(tmp_path: Path) -> None:
    left = run_missing(PILOT, tmp_path, 10, lambda task, variant, out: finish(task, variant, out, 2.5))
    assert spent(tmp_path) == 7.5
    assert len(left) == len(plan(PILOT)) - 3


def test_runner_resumes_and_never_repeats(tmp_path: Path) -> None:
    finish(PILOT[0], "puro", tmp_path, None)
    assert spent(tmp_path) == RUN_LIMIT_USD
    ran: list[tuple[str, str]] = []

    def execute(task: Task, variant: str, output: Path) -> None:
        ran.append((task.id, variant))
        finish(task, variant, output, 0.1)

    assert run_missing(PILOT, tmp_path, 10, execute) == []
    assert len(ran) == len(plan(PILOT)) - 1 and (PILOT[0].id, "puro") not in ran


def test_search_counts_finding_delivering_and_staying_quiet() -> None:
    right = Question("a", frozenset({("n.md", "certo")}))
    no_answer = Question("b", frozenset())
    good, late = Hit("n.md", "certo", True), Hit("n.md", "certo", False)
    noise, skipped = Hit("n.md", "outro", True), Hit("n.md", "outro", False)
    summary = summarize_search(
        [
            (right, [noise, good]),
            (right, [skipped, late]),
            (right, [skipped, skipped, skipped, late]),
            (no_answer, [skipped]),
            (no_answer, [noise]),
        ]
    )
    assert (summary.found_in_top, summary.delivered, summary.answerable) == (2, 1, 3)
    assert (summary.selected_right, summary.selected) == (1, 3)
    assert (summary.kept_quiet, summary.unanswerable) == (1, 2)


def test_search_waits_for_the_author_to_review_the_answers(tmp_path: Path) -> None:
    file = tmp_path / "busca.json"
    file.write_text(json.dumps({"revisadoPeloAutor": False, "perguntas": []}))
    with pytest.raises(ValueError, match="revisadas"):
        load_questions(file)


def test_unknown_task_name_is_an_error() -> None:
    with pytest.raises(ValueError, match="desconhecida"):
        load_tasks(ROOT, ["nao-existe"])


def patch_of(path: str, *lines: str) -> str:
    body = "\n".join(lines)
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@ x\n{body}\n"


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        (["+const a: any = b as any;", "+const c: Record<string, any> = {};"], (3, 0, 0)),
        (["+// any texto", '+const many = "any";', "+if (any) go();"], (0, 0, 0)),
        (["-const a: any = 1;", "+  const a: any = 1;"], (0, 0, 0)),
        (["+try { a(); } catch {", "+  // tudo bem", "+}"], (0, 1, 0)),
        ([" try { a(); } catch (error) {", "-  report(error);", " }"], (0, 1, 0)),
        (["+a().catch(() => {});", "+b().catch(() => undefined);"], (0, 2, 0)),
        (["+} catch (error) {", "+  report(error);", "+}"], (0, 0, 0)),
        (
            ['+const s = { color: "#FF00aa", background: "rgba(0,0,0,0.5)" };', '+const id = "#12";'],
            (0, 0, 2),
        ),
    ],
)
def test_quality_counts_only_what_the_change_brought(
    lines: list[str], expected: tuple[int, int, int]
) -> None:
    found = measure_quality(patch_of("src/a.ts", *lines))
    assert (found.any_types, found.silent_catches, found.fixed_colors) == expected


def test_quality_reads_only_app_code() -> None:
    bad = '+const a: any = "#ffffff";'
    test_file = measure_quality(patch_of("src/__tests__/a.ts", bad))
    assert test_file.has_tests and test_file.broken_rules == 0
    assert measure_quality(patch_of("README.md", bad)).broken_rules == 0
    assert measure_quality(patch_of("src/styles/colors.ts", '+const a = "#ffffff";')).fixed_colors == 0


def test_quality_report_groups_by_variant(tmp_path: Path) -> None:
    for name, line in (("a", "+let a: any;"), ("b", "+let a = 1;")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "resultado.json").write_text(json.dumps({"task": "t", "variant": "puro"}))
        (tmp_path / name / "mudancas.patch").write_text(patch_of("src/a.ts", line))
    assert "| puro | 2 | 1 | 0 de 2 |" in quality_report([tmp_path / "a", tmp_path / "b"])


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ("...\n19 passed in 2.10s\n", HiddenResult(19, 0)),
        ("===== \x1b[31m2 failed\x1b[0m, 17 passed, 1 warning in 3.21s =====", HiddenResult(17, 2)),
        ("1 passed, 2 errors in 0.50s", HiddenResult(1, 2)),
        ("5 passed in 65.00s (0:01:05)", HiddenResult(5, 0)),
        ("no tests ran in 0.01s", HiddenResult(0, 1)),
        ("", HiddenResult(0, 1)),
    ],
)
def test_parse_pytest(output: str, expected: HiddenResult) -> None:
    assert parse_pytest(output) == expected


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        (["+def a(x: Any) -> Any: ...", "+b: dict[str, Any] = {}"], (3, 0)),
        (["+from typing import Any", "+# Any texto"], (0, 0)),
        (["+    except Exception as error:", "+        # tudo bem", "+        pass"], (0, 1)),
        (["+    except:", "+        pass"], (0, 1)),
        (["+    except ValueError:", "+        pass"], (0, 0)),
        (["+    except Exception:", "+        raise"], (0, 0)),
        (['+color = "#ffffff"'], (0, 0)),
    ],
)
def test_quality_reads_python(lines: list[str], expected: tuple[int, int]) -> None:
    found = measure_quality(patch_of("app/a.py", *lines))
    assert (found.any_types, found.silent_catches, found.fixed_colors) == (*expected, 0)


def test_quality_knows_python_tests() -> None:
    found = measure_quality(patch_of("tests/fake.py", "+a: Any = 1"))
    assert found.has_tests and found.broken_rules == 0


def test_repeated_runs_go_one_lap_at_a_time() -> None:
    order = plan(PILOT, ("puro", "completo"), times=2)
    assert len(order) == 4 * len(PILOT)
    assert sorted(variant for _, variant in order[: 2 * len(PILOT)]) == sorted(
        ["puro", "completo"] * len(PILOT)
    )
    assert [order[0][1], order[2 * len(PILOT)][1]] == ["puro", "completo"]


def test_repeated_runs_resume_where_they_stopped(tmp_path: Path) -> None:
    ran: list[tuple[str, str]] = []

    def execute(task: Task, variant: str, output: Path) -> None:
        ran.append((task.id, variant))
        finish(task, variant, output, 0.1, len(ran))

    assert len(run_missing(PILOT, tmp_path, 3.25, execute, ("puro",), times=3)) == 3 * len(PILOT) - 3
    assert run_missing(PILOT, tmp_path, 10, execute, ("puro",), times=3) == []
    assert sorted(ran) == sorted((task.id, "puro") for task in PILOT * 3)


def test_runner_stops_when_a_run_is_cut_short(tmp_path: Path) -> None:
    """A cota do plano acabou no meio: as próximas cairiam igual, e a cortada não vale nota."""

    def execute(task: Task, variant: str, output: Path) -> None:
        finish(task, variant, output, 0.4, status="erro")

    left = run_missing(PILOT, tmp_path, 10, execute, ("puro",))
    assert len(left) == len(PILOT) - 1
    [folder] = run_dirs(tmp_path)
    folder.rename(folder.with_name(f"{OUT_OF_QUOTA}{folder.name}"))
    assert run_dirs(tmp_path) == [] and spent(tmp_path) == 0.4
    assert len(run_missing(PILOT, tmp_path, 10, execute, ("puro",))) == len(PILOT) - 1


def test_report_shows_the_spread_of_each_task() -> None:
    report = build_report([replace(GRADE, cost_usd=1.0), replace(GRADE, cost_usd=1.5, correct=False)])
    assert "| 1 de 2 | US$ 2,50 | US$ 1,00 a US$ 1,50 |" in report
