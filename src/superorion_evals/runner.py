"""Roda as execuções que faltam com o `orion avaliar`, sem passar do teto de gasto."""

import json
import subprocess
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from superorion_evals.tasks import Task

VARIANTS = ("puro", "completo", "sem-revisor", "leve")
RUN_LIMIT_USD = 3.0
# O Claude para um pouco antes ou depois do limite; abaixo disto, o motivo foi outro.
NEAR_LIMIT = 0.9
# Pasta renomeada à mão quando a cota do plano acabou no meio: não vale nota, mas o gasto conta.
OUT_OF_QUOTA = "sem-cota-"


class HasId(Protocol):
    @property
    def id(self) -> str: ...


def plan[T: HasId](
    tasks: list[T], variants: tuple[str, ...] = VARIANTS, times: int = 1
) -> list[tuple[T, str]]:
    """Uma volta inteira por vez, com cada tarefa começando por uma variante diferente.

    Se o teto parar a rodada no meio, todas as tarefas terão rodado quase o mesmo número de vezes.
    """
    order = []
    for lap in range(times):
        for index, task in enumerate(tasks):
            turn = (lap + index) % len(variants)
            order += [(task, variant) for variant in variants[turn:] + variants[:turn]]
    return order


def run_dirs(output: Path) -> list[Path]:
    folders = sorted(file.parent for file in output.glob("*/*/resultado.json"))
    return [folder for folder in folders if not folder.name.startswith(OUT_OF_QUOTA)]


def spent(output: Path, limit_usd: float = RUN_LIMIT_USD) -> float:
    """Soma o que já foi gasto. Execução sem custo informado conta pelo limite, para nunca somar a menos."""
    total = 0.0
    for folder in output.glob("*/*"):
        result = folder / "resultado.json"
        cost = json.loads(result.read_text())["costUsd"] if result.exists() else None
        total += limit_usd if cost is None else cost
    return total


def runs_of(output: Path, task_id: str, variant: str) -> list[Path]:
    return sorted((output / task_id).glob(f"{variant}-20*"))


def cut_short(folder: Path, limit_usd: float) -> bool:
    """Caiu bem antes do limite de gasto: pode ser a cota do plano, e as próximas cairiam também."""
    file = folder / "resultado.json"
    if not file.exists():
        return True
    result = json.loads(file.read_text())
    # As revisões do agente revisor não gravam a situação.
    return result.get("status") == "erro" and (result["costUsd"] or 0) < limit_usd * NEAR_LIMIT


def execute_with_orion(task: Task, variant: str, output: Path, limit_usd: float = RUN_LIMIT_USD) -> None:
    command = ["orion", "avaliar", str(task.orion_file), "--variante", variant]
    limits = ["--orcamento", str(limit_usd), "--saida", str(output)]
    subprocess.run([*command, *limits], stdin=subprocess.DEVNULL, check=True)


def missing[T: HasId](
    tasks: list[T], output: Path, variants: tuple[str, ...], times: int
) -> list[tuple[T, str]]:
    done = Counter(
        {(task.id, item): len(runs_of(output, task.id, item)) for task in tasks for item in variants}
    )
    pending = []
    for task, variant in plan(tasks, variants, times):
        if done[task.id, variant] > 0:
            done[task.id, variant] -= 1
        else:
            pending.append((task, variant))
    return pending


def run_missing[T: HasId](
    tasks: list[T],
    output: Path,
    ceiling_usd: float,
    execute: Callable[[T, str, Path], None],
    variants: tuple[str, ...] = VARIANTS,
    limit_usd: float = RUN_LIMIT_USD,
    times: int = 1,
) -> list[tuple[str, str]]:
    """Para antes de uma execução que poderia estourar o teto, ou depois de uma que caiu no meio.

    Devolve as que ficaram sem rodar.
    """
    pending = missing(tasks, output, variants, times)
    while pending:
        if spent(output, limit_usd) + limit_usd > ceiling_usd:
            break
        task, variant = pending.pop(0)
        execute(task, variant, output)
        folders = runs_of(output, task.id, variant)
        if folders and cut_short(folders[-1], limit_usd):
            print(f"Parei: {folders[-1].name} de {task.id} caiu antes do limite. Confira o motivo.")
            break
    return [(task.id, variant) for task, variant in pending]
