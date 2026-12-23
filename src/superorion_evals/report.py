"""Relatório em Markdown: a tabela completa, com as execuções que deram errado."""

from superorion_evals.grading import Grade
from superorion_evals.metrics import summarize_all


def number(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def usd(value: float | None) -> str:
    return "sem dado" if value is None else f"US$ {number(value, 2)}"


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


def build_report(grades: list[Grade]) -> str:
    summaries = [
        [
            item.variant,
            f"{item.correct} de {item.runs}",
            usd(item.total_cost_usd),
            usd(item.cost_per_correct_usd) if item.correct else "nenhum acerto",
            f"{number(item.median_duration_s, 0)} s",
            str(item.out_of_scope_files),
        ]
        for item in summarize_all(grades)
    ]
    runs = [
        [
            grade.task,
            grade.variant,
            "certa" if grade.correct else "errada",
            f"{grade.hidden_passed} de {grade.hidden_passed + grade.hidden_failed}",
            grade.status,
            usd(grade.cost_usd),
            f"{number(grade.duration_s, 0)} s",
            "sem rastro" if grade.web_uses is None else str(grade.web_uses),
        ]
        for grade in sorted(grades, key=lambda grade: (grade.task, grade.variant, grade.run))
    ]
    return (
        "\n\n".join(
            [
                "# Resultado",
                "## Por variante",
                table(
                    [
                        "Variante",
                        "Acertos",
                        "Custo",
                        "Custo por acerto",
                        "Tempo mediano",
                        "Arquivos fora do escopo",
                    ],
                    summaries,
                ),
                "## Todas as execuções",
                table(
                    [
                        "Tarefa",
                        "Variante",
                        "Resultado",
                        "Testes ocultos",
                        "Situação",
                        "Custo",
                        "Tempo",
                        "Buscas na web",
                    ],
                    runs,
                ),
                "O custo é o equivalente em preço de API, informado pelo Claude Code.",
            ]
        )
        + "\n"
    )
