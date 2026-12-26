"""Relatório em Markdown: a tabela completa, com as execuções que deram errado."""

from collections import defaultdict

from superorion_evals.grading import Grade
from superorion_evals.metrics import summarize_all


def number(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def usd(value: float | None) -> str:
    return "sem dado" if value is None else f"US$ {number(value, 2)}"


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join(f"| {' | '.join(line)} |" for line in lines)


def spread(values: list[float]) -> str:
    """Do menor ao maior: com poucas execuções, isso diz mais do que uma média."""
    low, high = usd(min(values)), usd(max(values))
    return low if low == high else f"{low} a {high}"


def task_rows(grades: list[Grade]) -> list[list[str]]:
    groups: defaultdict[tuple[str, str], list[Grade]] = defaultdict(list)
    for grade in grades:
        groups[grade.task, grade.variant].append(grade)
    rows = []
    for (task, variant), items in sorted(groups.items()):
        costs = [item.cost_usd for item in items if item.cost_usd is not None]
        [summary] = summarize_all(items)
        correct = f"{summary.correct} de {summary.runs}"
        rows.append(
            [
                task,
                variant,
                correct,
                usd(summary.cost_per_correct_usd),
                spread(costs) if costs else "sem dado",
            ]
        )
    return rows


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
                "## Por tarefa",
                table(
                    ["Tarefa", "Variante", "Acertos", "Custo por acerto", "Custo de cada execução"],
                    task_rows(grades),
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
