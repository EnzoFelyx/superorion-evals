import json
from dataclasses import replace
from pathlib import Path

import pytest

from superorion_evals.grading import Grade, HiddenResult, count_web_uses, outside_scope, parse_jest
from superorion_evals.metrics import summarize_all
from superorion_evals.report import build_report
from superorion_evals.runner import RUN_LIMIT_USD, VARIANTS, plan, run_missing, spent
from superorion_evals.tasks import Task, load_tasks

ROOT = Path(__file__).parent.parent
TASKS = load_tasks(ROOT)
GRADE = Grade("r1", "t", "puro", "sonnet", True, "terminou", 3, 0, {"lint": True}, 0.5, 60.0, (), 0)


def finish(task: Task, variant: str, output: Path, cost: float | None) -> None:
    folder = output / task.id / f"{variant}-2026"
    folder.mkdir(parents=True)
    (folder / "resultado.json").write_text(json.dumps({"costUsd": cost}))


def test_tasks_do_not_leak_the_hidden_side() -> None:
    assert len(TASKS) == 2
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
    order = [variant for _, variant in plan(TASKS)]
    assert order[:3] == list(VARIANTS)
    assert order[3] == VARIANTS[1]
    assert sorted(order[3:]) == sorted(VARIANTS)


def test_runner_stops_before_the_ceiling(tmp_path: Path) -> None:
    left = run_missing(TASKS, tmp_path, 10, lambda task, variant, out: finish(task, variant, out, 2.5))
    assert spent(tmp_path) == 7.5
    assert len(left) == 3


def test_runner_resumes_and_never_repeats(tmp_path: Path) -> None:
    finish(TASKS[0], "puro", tmp_path, None)
    assert spent(tmp_path) == RUN_LIMIT_USD
    ran: list[tuple[str, str]] = []

    def execute(task: Task, variant: str, output: Path) -> None:
        ran.append((task.id, variant))
        finish(task, variant, output, 0.1)

    assert run_missing(TASKS, tmp_path, 10, execute) == []
    assert len(ran) == 5 and (TASKS[0].id, "puro") not in ran
