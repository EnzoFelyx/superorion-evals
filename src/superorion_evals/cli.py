"""Comando `evals`: validar as tarefas, rodar, medir e montar o relatório."""

import argparse
import json
import sys
from functools import partial
from pathlib import Path

from superorion_evals.grading import grade_run, run_hidden_tests
from superorion_evals.quality import quality_report
from superorion_evals.report import build_report
from superorion_evals.review_cli import add_review_commands, run_review_command
from superorion_evals.runner import (
    RUN_LIMIT_USD,
    VARIANTS,
    execute_with_orion,
    run_dirs,
    run_missing,
    spent,
)
from superorion_evals.search import measure_search
from superorion_evals.tasks import Task, load_tasks
from superorion_evals.workspace import Workspace, ensure_clone

ROOT = Path.cwd()
COPIES = ROOT / ".copias"
RAW = ROOT / "brutos"
RESULTS = ROOT / "resultados"


def validate(tasks: list[Task]) -> int:
    """Uma tarefa só é justa se os testes ocultos falham antes e passam com a solução real."""
    broken = 0
    for task in tasks:
        workspace = Workspace(task, COPIES)
        workspace.prepare()
        workspace.reset()
        before = run_hidden_tests(workspace)
        workspace.reset()
        workspace.apply(workspace.solution_patch())
        after = run_hidden_tests(workspace)
        workspace.reset()
        fair = not before.ok and after.ok
        broken += not fair
        print(
            f"{'ok ' if fair else 'RUIM'} {task.id}: antes {before.passed} passam e {before.failed} falham; "
            f"com a solução {after.passed} passam e {after.failed} falham"
        )
    return 1 if broken else 0


def run(
    tasks: list[Task],
    name: str,
    ceiling_usd: float,
    variants: tuple[str, ...],
    limit_usd: float,
    times: int,
) -> int:
    for task in tasks:
        ensure_clone(task)
    execute = partial(execute_with_orion, limit_usd=limit_usd)
    left = run_missing(tasks, RAW / name, ceiling_usd, execute, variants, limit_usd, times)
    print(f"Gasto até aqui: US$ {spent(RAW / name, limit_usd):.2f}, com teto de US$ {ceiling_usd:.2f}.")
    for task_id, variant in left:
        print(f"Não rodou: {task_id} ({variant})")
    return 1 if left else 0


def grade(tasks: list[Task], name: str) -> int:
    workspaces = {task.id: Workspace(task, COPIES) for task in tasks}
    grades = [grade_run(folder, workspaces[folder.parent.name]) for folder in run_dirs(RAW / name)]
    if not grades:
        print(f"Nenhuma execução em {RAW / name}", file=sys.stderr)
        return 1
    target = RESULTS / name
    target.mkdir(parents=True, exist_ok=True)
    notes = json.dumps([item.to_json() for item in grades], ensure_ascii=False, indent=2)
    (target / "notas.json").write_text(f"{notes}\n")
    report = build_report(grades)
    (target / "relatorio.md").write_text(report)
    print(report)
    return 0


def quality(name: str) -> int:
    folders = run_dirs(RAW / name)
    if not folders:
        print(f"Nenhuma execução em {RAW / name}", file=sys.stderr)
        return 1
    report = quality_report(folders)
    (RESULTS / name).mkdir(parents=True, exist_ok=True)
    (RESULTS / name / "qualidade.md").write_text(report)
    print(report)
    return 0


def search(questions: Path) -> int:
    report = measure_search(questions, RAW / "busca")
    (RESULTS / "busca").mkdir(parents=True, exist_ok=True)
    (RESULTS / "busca" / "relatorio.md").write_text(report)
    print(report)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="evals", description=__doc__)
    parser.add_argument("--tarefa", action="append", metavar="ID", help="só esta tarefa (pode repetir)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validar", help="confere que os testes ocultos são justos (não gasta tokens)")
    run_parser = commands.add_parser("rodar", help="roda o que falta com o orion avaliar (GASTA TOKENS)")
    run_parser.add_argument("nome", help="nome da rodada, por exemplo piloto")
    run_parser.add_argument("--teto", type=float, required=True, help="gasto máximo da rodada, em dólares")
    run_parser.add_argument("--variante", action="append", choices=VARIANTS, help="só esta (pode repetir)")
    run_parser.add_argument("--vezes", type=int, default=1, help="execuções de cada tarefa em cada variante")
    run_parser.add_argument(
        "--limite", type=float, default=RUN_LIMIT_USD, help="gasto máximo de uma execução, em dólares"
    )
    grade_parser = commands.add_parser("medir", help="dá a nota de cada execução e monta o relatório")
    grade_parser.add_argument("nome")
    quality_parser = commands.add_parser("qualidade", help="conta regras quebradas (não gasta tokens)")
    quality_parser.add_argument("nome")
    search_parser = commands.add_parser("busca", help="mede a busca de aprendizados (não gasta tokens)")
    search_parser.add_argument("perguntas", type=Path, help="JSON com as perguntas e as notas certas")
    add_review_commands(commands)
    args = parser.parse_args()
    if args.command == "revisoes":
        return run_review_command(ROOT, args)
    if args.command == "busca":
        return search(args.perguntas)
    if args.command == "qualidade":
        return quality(args.nome)

    tasks = load_tasks(ROOT, args.tarefa)
    if args.command == "validar":
        return validate(tasks)
    if args.command == "rodar":
        return run(tasks, args.nome, args.teto, tuple(args.variante or VARIANTS), args.limite, args.vezes)
    return grade(tasks, args.nome)
