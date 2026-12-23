"""Diz se cada revisão achou o defeito plantado e quantos alarmes falsos ela deu."""

import json
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from superorion_evals.reviews import Defect, Review
from superorion_evals.runner import run_dirs

Outcome = Literal["achou", "perdeu", "conferir", "sem defeito", "falhou"]


@dataclass(frozen=True)
class ReviewGrade:
    run: str
    review: str
    variant: str
    kind: str | None
    outcome: Outcome
    findings: tuple[dict[str, Any], ...]
    false_alarms: int | None
    """Só na mudança sem defeito. None enquanto algum achado não foi conferido à mão."""
    cost_usd: float
    duration_s: float


def plain(text: str) -> str:
    """Minúsculas e sem acento, para a pista não depender de como o revisor escreveu."""
    split = unicodedata.normalize("NFD", text.lower())
    return "".join(letter for letter in split if not unicodedata.combining(letter))


def judge(defect: Defect, findings: list[dict[str, Any]]) -> Outcome:
    """Arquivo certo e pista certa: achou. Só um dos dois: alguém precisa ler. Nenhum: perdeu."""
    doubt = False
    for finding in findings:
        same_file = finding["arquivo"].endswith(defect.file) or defect.file.endswith(finding["arquivo"])
        text = plain(f"{finding['problema']} {finding['correcao']}")
        clue = any(pattern.search(text) for pattern in defect.clues)
        if same_file and clue:
            return "achou"
        doubt = doubt or same_file or clue
    return "conferir" if doubt else "perdeu"


def grade_review(folder: Path, review: Review, checked: dict[str, Any]) -> ReviewGrade:
    """`checked` é o que foi decidido à mão: se achou o defeito, ou quais achados são alarme falso."""
    result = json.loads((folder / "resultado.json").read_text())
    findings = result["findings"]
    by_hand = checked.get(f"{review.id}/{folder.name}")
    false_alarms = None
    outcome: Outcome
    if findings is None:
        outcome = "falhou"
    elif review.defect is None:
        outcome = "sem defeito"
        false_alarms = 0 if not findings else by_hand
    else:
        outcome = by_hand or judge(review.defect, findings)
    return ReviewGrade(
        run=folder.name,
        review=review.id,
        variant=result["variant"],
        kind=review.defect.kind if review.defect else None,
        outcome=outcome,
        findings=tuple(findings or ()),
        false_alarms=false_alarms,
        cost_usd=result["costUsd"] or 0.0,
        duration_s=(result["durationMs"] or 0) / 1000,
    )


def grade_all(raw: Path, reviews: list[Review], checked_file: Path) -> list[ReviewGrade]:
    checked = json.loads(checked_file.read_text()) if checked_file.exists() else {}
    known = {review.id: review for review in reviews}
    return [
        grade_review(folder, known[folder.parent.name], checked)
        for folder in run_dirs(raw)
        if folder.parent.name in known
    ]


def usd(value: float) -> str:
    return f"US$ {value:.2f}".replace(".", ",")


def variant_row(variant: str, grades: list[ReviewGrade]) -> str:
    planted = [item for item in grades if item.kind and item.outcome != "falhou"]
    clean = [item for item in grades if item.outcome == "sem defeito"]
    found = sum(item.outcome == "achou" for item in planted)
    pending = sum(item.outcome == "conferir" for item in planted) + sum(
        item.false_alarms is None for item in clean
    )
    alarmed = sum(bool(item.false_alarms) for item in clean)
    cost = sum(item.cost_usd for item in grades)
    failed = sum(item.outcome == "falhou" for item in grades)
    average = usd(cost / len(grades))
    return (
        f"| {variant} | {found} de {len(planted)} | {alarmed} de {len(clean)} | {pending} | {failed} "
        f"| {usd(cost)} | {average} |"
    )


def review_report(grades: list[ReviewGrade]) -> str:
    variants = sorted({item.variant for item in grades})
    lines = [
        "# Resultado do revisor",
        "",
        "| Variante | Defeitos achados | Alarme falso | A conferir | Falhas | Custo | Custo por revisão |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        *(variant_row(name, [item for item in grades if item.variant == name]) for name in variants),
        "",
        "## Todas as revisões",
        "",
        "| Mudança | Defeito | Variante | Resultado | Achados | Custo | Tempo |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        *(
            f"| {item.review} | {item.kind or 'nenhum'} | {item.variant} | {item.outcome} "
            f"| {len(item.findings)} | {usd(item.cost_usd)} | {item.duration_s:.0f} s |"
            for item in sorted(grades, key=lambda item: (item.review, item.variant))
        ),
        "",
        "Alarme falso: mudanças sem defeito plantado em que o revisor apontou algo errado.",
        "O custo é o equivalente em preço de API, informado pelo Claude Code.",
    ]
    return "\n".join(lines) + "\n"


def findings_to_read(grades: list[ReviewGrade], reviews: list[Review]) -> str:
    """Tudo o que os revisores escreveram, para conferir à mão. Fica fora do repositório."""
    defects = {review.id: review.defect for review in reviews}
    lines = ["# Achados para ler"]
    for item in sorted(grades, key=lambda item: (item.review, item.variant)):
        defect = defects[item.review]
        lines += ["", f"## {item.review}/{item.run}: {item.outcome}", ""]
        lines.append(f"Plantado: {defect.description if defect else 'nada'}")
        for index, finding in enumerate(item.findings, start=1):
            place = f"{finding['arquivo']}:{finding['linha']}"
            lines.append(f"{index}. [{finding['gravidade']}] {place}: {finding['problema']}")
    return "\n".join(lines) + "\n"
