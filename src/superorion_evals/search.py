"""Mede a busca de aprendizados do SuperOrion: acha a nota certa? traz trecho inútil?

As perguntas ficam no repositório privado do SuperOrion, porque citam as minhas notas. Aqui só há contas.
"""

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TOP = 3


@dataclass(frozen=True)
class Question:
    text: str
    right: frozenset[tuple[str, str]]
    """Nota e título dos aprendizados que ajudam. Vazio quando nenhum ajuda, e o certo é não trazer nada."""


@dataclass(frozen=True)
class Hit:
    file: str
    title: str
    selected: bool
    """Passou do corte de relevância e entraria no pedido do agente."""


@dataclass(frozen=True)
class SearchSummary:
    answerable: int
    found_in_top: int
    """Perguntas com um trecho certo entre os três primeiros."""
    delivered: int
    """Perguntas em que um trecho certo passou do corte e chegaria ao agente."""
    selected: int
    selected_right: int
    unanswerable: int
    kept_quiet: int
    """Perguntas sem resposta nas notas em que a busca não trouxe nada."""


Search = Callable[[str], list[dict[str, Any]]]


def load_questions(file: Path) -> list[Question]:
    data = json.loads(file.read_text())
    if not data["revisadoPeloAutor"]:
        raise ValueError("as respostas certas ainda não foram revisadas: medir antes disso não vale")
    return [
        Question(item["texto"], frozenset((right["nota"], right["titulo"]) for right in item["certas"]))
        for item in data["perguntas"]
    ]


def search_with_orion(text: str) -> list[dict[str, Any]]:
    done = subprocess.run(["orion", "buscar", text, "--json"], capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"orion buscar falhou: {done.stderr.strip()}")
    rows: list[dict[str, Any]] = json.loads(done.stdout)
    return rows


def to_hits(rows: list[dict[str, Any]]) -> list[Hit]:
    # O título vem com o caminho dentro da nota: "nota > Aprendizados > data — tema".
    return [Hit(row["file"], row["heading"].split(" > ")[-1], row["selected"]) for row in rows]


def summarize_search(results: list[tuple[Question, list[Hit]]]) -> SearchSummary:
    def is_right(question: Question, hit: Hit) -> bool:
        return (hit.file, hit.title) in question.right

    answerable = [(question, hits) for question, hits in results if question.right]
    unanswerable = [hits for question, hits in results if not question.right]
    selected = [(question, hit) for question, hits in results for hit in hits if hit.selected]
    return SearchSummary(
        answerable=len(answerable),
        found_in_top=sum(any(is_right(q, hit) for hit in hits[:TOP]) for q, hits in answerable),
        delivered=sum(any(hit.selected and is_right(q, hit) for hit in hits) for q, hits in answerable),
        selected=len(selected),
        selected_right=sum(is_right(question, hit) for question, hit in selected),
        unanswerable=len(unanswerable),
        kept_quiet=sum(not any(hit.selected for hit in hits) for hits in unanswerable),
    )


def build_search_report(item: SearchSummary) -> str:
    return f"""# Busca de aprendizados

{item.answerable + item.unanswerable} perguntas, com a resposta certa marcada por mim antes de rodar.

| Medida | Resultado |
| --- | --- |
| Nota certa entre os {TOP} primeiros trechos | {item.found_in_top} de {item.answerable} |
| Nota certa chegaria ao agente (passou do corte) | {item.delivered} de {item.answerable} |
| Trechos úteis entre os que chegariam ao agente | {item.selected_right} de {item.selected} |
| Não trouxe nada quando nenhuma nota ajudava | {item.kept_quiet} de {item.unanswerable} |
"""


def measure_search(questions_file: Path, raw: Path, search: Search = search_with_orion) -> str:
    questions = load_questions(questions_file)
    rows = [search(question.text) for question in questions]
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "trechos.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    results = [(question, to_hits(found)) for question, found in zip(questions, rows, strict=True)]
    return build_search_report(summarize_search(results))
