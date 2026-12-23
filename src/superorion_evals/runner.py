"""Roda as execuções que faltam com o `orion avaliar`, sem passar do teto de gasto."""

import json
import subprocess
from collections.abc import Callable
from pathlib import Path

from superorion_evals.tasks import Task

VARIANTS = ("puro", "completo", "sem-revisor", "leve")
RUN_LIMIT_USD = 3.0

Execute = Callable[[Task, str, Path], None]


def plan(tasks: list[Task], variants: tuple[str, ...] = VARIANTS) -> list[tuple[Task, str]]:
    """Cada tarefa começa por uma variante diferente, para nenhuma ser sempre a primeira."""
    order = []
    for index, task in enumerate(tasks):
        turn = index % len(variants)
        order += [(task, variant) for variant in variants[turn:] + variants[:turn]]
    return order


def run_dirs(output: Path) -> list[Path]:
    return sorted(file.parent for file in output.glob("*/*/resultado.json"))


def spent(output: Path) -> float:
    """Soma o que já foi gasto. Execução sem custo informado conta pelo limite, para nunca somar a menos."""
    total = 0.0
    for folder in output.glob("*/*"):
        result = folder / "resultado.json"
        cost = json.loads(result.read_text())["costUsd"] if result.exists() else None
        total += RUN_LIMIT_USD if cost is None else cost
    return total


def execute_with_orion(task: Task, variant: str, output: Path) -> None:
    command = ["orion", "avaliar", str(task.orion_file), "--variante", variant]
    limits = ["--orcamento", str(RUN_LIMIT_USD), "--saida", str(output)]
    subprocess.run([*command, *limits], stdin=subprocess.DEVNULL, check=True)


def run_missing(
    tasks: list[Task],
    output: Path,
    ceiling_usd: float,
    execute: Execute = execute_with_orion,
    variants: tuple[str, ...] = VARIANTS,
) -> list[tuple[str, str]]:
    """Para antes de uma execução que poderia estourar o teto e devolve as que ficaram sem rodar."""
    pending = [
        (task, variant)
        for task, variant in plan(tasks, variants)
        if not list((output / task.id).glob(f"{variant}-20*"))
    ]
    while pending:
        if spent(output) + RUN_LIMIT_USD > ceiling_usd:
            break
        task, variant = pending.pop(0)
        execute(task, variant, output)
    return [(task.id, variant) for task, variant in pending]
