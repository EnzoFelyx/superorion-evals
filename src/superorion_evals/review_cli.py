"""Comando `evals revisoes`: conferir as mudanças, rodar os revisores e dar as notas."""

import argparse
import sys
from pathlib import Path
from typing import Any

from superorion_evals.review_check import is_fair
from superorion_evals.review_grade import findings_to_read, grade_all, review_report
from superorion_evals.review_run import REVIEW_LIMIT_USD, REVIEW_VARIANTS, execute_review
from superorion_evals.reviews import load_reviews
from superorion_evals.runner import run_missing, spent


def add_review_commands(commands: Any) -> None:
    parser: argparse.ArgumentParser = commands.add_parser("revisoes", help="mede o agente revisor")
    parser.add_argument("--revisao", action="append", metavar="ID", help="só esta mudança (pode repetir)")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("validar", help="confere que lint, tipos e testes não acusam os defeitos (não gasta)")
    run = actions.add_parser("rodar", help="chama os revisores que faltam (GASTA TOKENS)")
    run.add_argument("nome")
    run.add_argument("--teto", type=float, required=True, help="gasto máximo da rodada, em dólares")
    run.add_argument("--variante", action="append", choices=REVIEW_VARIANTS, help="só esta (pode repetir)")
    grade = actions.add_parser("medir", help="dá as notas e lista o que falta conferir à mão")
    grade.add_argument("nome")


def run_review_command(root: Path, args: argparse.Namespace) -> int:
    reviews = load_reviews(root, args.revisao)
    if args.action == "validar":
        unfair = 0
        for review in reviews:
            fair, reason = is_fair(review, root / ".copias" / "revisoes")
            unfair += not fair
            print(f"{'ok ' if fair else 'RUIM'} {review.id}: {reason}", flush=True)
        return 1 if unfair else 0

    raw = root / "brutos" / args.nome
    if args.action == "rodar":
        variants = tuple(args.variante or REVIEW_VARIANTS)
        left = run_missing(reviews, raw, args.teto, execute_review, variants, REVIEW_LIMIT_USD)
        print(f"Gasto até aqui: US$ {spent(raw, REVIEW_LIMIT_USD):.2f}, com teto de US$ {args.teto:.2f}.")
        for review_id, variant in left:
            print(f"Não rodou, para não passar do teto: {review_id} ({variant})")
        return 1 if left else 0

    results = root / "resultados" / args.nome
    grades = grade_all(raw, reviews, results / "conferencia.json")
    if not grades:
        print(f"Nenhuma revisão em {raw}", file=sys.stderr)
        return 1
    results.mkdir(parents=True, exist_ok=True)
    report = review_report(grades)
    (results / "relatorio.md").write_text(report)
    (raw / "achados.md").write_text(findings_to_read(grades, reviews))
    print(report)
    return 0
