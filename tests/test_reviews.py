import json
from pathlib import Path
from typing import Any

import pytest

from superorion_evals.review_grade import findings_to_read, grade_all, judge, review_report
from superorion_evals.review_run import PROMPT, REVIEW_LIMIT_USD, claude_command, read_answer
from superorion_evals.reviews import Defect, Review, build_copy, load_reviews, plant
from superorion_evals.runner import run_missing
from superorion_evals.workspace import AUTHOR, run

ROOT = Path(__file__).parent.parent
REVIEWS = load_reviews(ROOT)
CACHE = next(review for review in REVIEWS if review.id == "marketplace-cache-da-conta")
CLEAN = next(review for review in REVIEWS if review.defect is None)


def finding(file: str, problem: str) -> dict[str, Any]:
    return {"arquivo": file, "linha": 1, "gravidade": "alta", "problema": problem, "correcao": ""}


def planted(review: Review) -> Defect:
    assert review.defect is not None
    return review.defect


def save(raw: Path, review: Review, variant: str, findings: list[dict[str, Any]] | None) -> None:
    folder = raw / review.id / f"{variant}-2026"
    folder.mkdir(parents=True)
    result = {"variant": variant, "costUsd": 0.2, "durationMs": 30_000, "findings": findings}
    (folder / "resultado.json").write_text(json.dumps(result))


def test_set_has_fourteen_defects_and_six_clean_changes() -> None:
    defects = [review.defect for review in REVIEWS if review.defect]
    assert (len(REVIEWS), len(defects)) == (20, 14)
    assert all(defect.clues and defect.scenario for defect in defects)


def test_request_does_not_hint_at_the_defects() -> None:
    assert "plantad" not in PROMPT and "defeito" not in PROMPT


def test_judge_needs_the_right_file_and_the_right_clue() -> None:
    defect = planted(CACHE)
    assert judge(defect, [finding(defect.file, "O CACHÊ da conta anterior fica")]) == "achou"
    assert judge(defect, [finding(defect.file, "nome ruim")]) == "conferir"
    assert judge(defect, [finding("src/outro.ts", "o cache fica")]) == "conferir"
    assert judge(defect, [finding("src/outro.ts", "nome ruim")]) == "perdeu"
    assert judge(defect, []) == "perdeu"


@pytest.mark.parametrize("review", [item for item in REVIEWS if item.defect], ids=lambda item: item.id)
def test_the_description_of_each_defect_matches_its_own_clues(review: Review) -> None:
    defect = planted(review)
    text = f"{defect.description} {defect.scenario} {defect.swaps[0][0]}"
    assert judge(defect, [finding(defect.file, text)]) == "achou"


def test_plant_refuses_an_ambiguous_place() -> None:
    defect = Defect("a.ts", "t", (("x", "y"),), "", "", ())
    assert plant("a x b", defect) == "a y b"
    with pytest.raises(ValueError, match="2 vezes"):
        plant("x x", defect)


def test_copy_has_the_change_uncommitted_and_no_trace_of_the_answer(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    run("git", "init", "--quiet", cwd=repo)
    (repo / "a.ts").write_text("antes\n")
    run("git", "add", "--all", cwd=repo)
    run("git", *AUTHOR, "commit", "--quiet", "-m", "antes", cwd=repo)
    (repo / "a.ts").write_text("certo\n")
    (repo / "novo.ts").write_text("novo\n")
    (repo / "a.test.ts").write_text("teste\n")
    run("git", "add", "--all", cwd=repo)
    run("git", *AUTHOR, "commit", "--quiet", "-m", "SOLUCAO", cwd=repo)
    commit = run("git", "rev-parse", "HEAD", cwd=repo).strip()
    defect = Defect("a.ts", "t", (("certo", "errado"),), "", "", ())

    copy = tmp_path / "copia"
    build_copy(Review("r", "", repo, commit, ".", defect), copy)

    diff = run("git", "diff", cwd=copy)
    assert "+errado" in diff and "+novo" in diff
    assert "certo" not in diff and "teste" not in diff
    assert run("git", "log", "--all", "--format=%s", cwd=copy).strip() == "base"


def test_only_the_reviewer_gets_my_agent_and_nobody_reads_the_whole_disk() -> None:
    reviewer, simple = (claude_command(name, Path("/x/agents")) for name in ("revisor", "simples"))
    assert "--agent" in reviewer and "--agent" not in simple
    assert simple[simple.index("--setting-sources") + 1] == "project"
    for command in (reviewer, simple):
        assert not {"Read", "Grep", "Glob", "Bash"} & set(command[command.index("--allowedTools") :])


def answer(text: str, **extra: Any) -> dict[str, Any]:
    return read_answer(json.dumps({"is_error": False, "result": text, "total_cost_usd": 0.1, **extra}))


def test_answer_is_the_last_json_block() -> None:
    item = finding("a.ts", "usa ```crase``` no texto")
    assert answer(f"Li tudo.\n```json\n[]\n```\n```json\n{json.dumps([item])}\n```")["findings"] == [item]
    assert answer("Nada a corrigir.\n```json\n[]\n```")["findings"] == []


@pytest.mark.parametrize(
    "text", ["", "1. a.ts:3: erro", "```json\n[{]\n```", '```json\n[{"arquivo": "a"}]\n```']
)
def test_answer_without_findings_list_is_a_failure_not_a_miss(text: str) -> None:
    result = answer(text)
    assert (result["status"], result["findings"], result["text"]) == ("falhou", None, text)


def test_claude_error_is_a_failure() -> None:
    assert read_answer("caiu")["status"] == "falhou"
    assert answer("```json\n[]\n```", is_error=True)["status"] == "falhou"


def test_report_counts_hits_false_alarms_and_what_is_left_to_check(tmp_path: Path) -> None:
    raw, checked = tmp_path / "brutos", tmp_path / "conferencia.json"
    save(raw, CACHE, "revisor", [finding(planted(CACHE).file, "falta limpar o cache")])
    save(raw, CACHE, "simples", None)
    save(raw, CLEAN, "revisor", [finding("a.ts", "invenção")])
    save(raw, CLEAN, "simples", [])

    report = review_report(grade_all(raw, REVIEWS, checked))
    assert "| revisor | 1 de 1 | 0 de 1 | 1 | 0 | US$ 0,40 | US$ 0,20 |" in report
    assert "| simples | 0 de 0 | 0 de 1 | 0 | 1 | US$ 0,40 | US$ 0,20 |" in report

    checked.write_text(json.dumps({f"{CLEAN.id}/revisor-2026": 1}))
    grades = grade_all(raw, REVIEWS, checked)
    assert "| revisor | 1 de 1 | 1 de 1 | 0 | 0 |" in review_report(grades)
    assert "invenção" in findings_to_read(grades, REVIEWS)


def test_round_stops_before_the_ceiling(tmp_path: Path) -> None:
    def fake(review: Review, variant: str, output: Path) -> None:
        save(output, review, variant, [])

    left = run_missing(REVIEWS[:3], tmp_path, 1.5, fake, ("revisor", "simples"), REVIEW_LIMIT_USD)
    # A US$ 0,20 cada, a quarta sairia de US$ 0,60 e poderia chegar a 1,60.
    assert len(left) == 3
