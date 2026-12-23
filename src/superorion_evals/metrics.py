"""As contas da avaliação. Entra uma lista de notas e sai um resumo por variante."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from statistics import median

from superorion_evals.grading import Grade


@dataclass(frozen=True)
class Summary:
    variant: str
    runs: int
    correct: int
    total_cost_usd: float | None
    """None quando alguma execução não informou o custo: melhor não somar do que somar a menos."""
    cost_per_correct_usd: float | None
    """Gasto de todas as execuções, inclusive as erradas, dividido pelos acertos. None sem acertos."""
    median_duration_s: float
    out_of_scope_files: int


def total_cost(grades: Iterable[Grade]) -> float | None:
    costs = [grade.cost_usd for grade in grades]
    known = [cost for cost in costs if cost is not None]
    return sum(known) if len(known) == len(costs) else None


def summarize(variant: str, grades: list[Grade]) -> Summary:
    correct = sum(grade.correct for grade in grades)
    cost = total_cost(grades)
    return Summary(
        variant=variant,
        runs=len(grades),
        correct=correct,
        total_cost_usd=cost,
        cost_per_correct_usd=cost / correct if cost is not None and correct else None,
        median_duration_s=median(grade.duration_s for grade in grades),
        out_of_scope_files=sum(len(grade.out_of_scope) for grade in grades),
    )


def summarize_all(grades: Iterable[Grade]) -> list[Summary]:
    by_variant: defaultdict[str, list[Grade]] = defaultdict(list)
    for grade in grades:
        by_variant[grade.variant].append(grade)
    return [summarize(variant, items) for variant, items in sorted(by_variant.items())]
