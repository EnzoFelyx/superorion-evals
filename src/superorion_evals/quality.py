"""Conta regras de qualidade quebradas numa solução. Só lê o patch: não roda código nem gasta tokens."""

import json
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from superorion_evals.report import table

SCRIPT = (".ts", ".tsx", ".js", ".jsx")
PYTHON = (".py",)
TEST = re.compile(r"\.(test|spec)\.[jt]sx?$|(^|/)(__tests__|tests)/|(^|/)test_[^/]+\.py$")
# É nestes arquivos que a cor deve ficar.
COLOR_HOME = re.compile(r"(colors?|theme|tokens)\.[jt]s$|(^|/)theme/", re.IGNORECASE)

ANY_TYPE = re.compile(r"(?::\s*|\bas\s+|[<,|]\s*)any\b(?!\s*:)")
# Só comentário dentro do bloco não trata o erro, então conta como vazio.
EMPTY_BLOCK = r"\{(?:\s|//[^\n]*|/\*.*?\*/)*\}"
SILENT_CATCH = re.compile(
    rf"\bcatch\s*(?:\([^)]*\)\s*)?{EMPTY_BLOCK}"
    rf"|\.catch\(\s*\([^)]*\)\s*=>\s*(?:{EMPTY_BLOCK}|null|undefined)\s*,?\s*\)",
    re.DOTALL,
)
PYTHON_ANY = re.compile(r"(?::|->|[\[|,(])\s*Any\b")
# `except ErroEspecífico: pass` seguido do tratamento é um estilo válido; o que esconde defeito é o amplo.
PYTHON_SILENT_EXCEPT = re.compile(
    r"\bexcept(?:\s+(?:Base)?Exception(?:\s+as\s+\w+)?)?\s*:(?:\s|#[^\n]*)*(?:pass\b|\.\.\.)"
)
FIXED_COLOR = re.compile(r"""["']#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})["']|\brgba?\(""", re.IGNORECASE)


@dataclass(frozen=True)
class Quality:
    any_types: int
    silent_catches: int
    fixed_colors: int
    has_tests: bool

    @property
    def broken_rules(self) -> int:
        return self.any_types + self.silent_catches + self.fixed_colors


@dataclass(frozen=True)
class FileChange:
    path: str
    before: str
    after: str
    """Os trechos do patch como eram e como ficaram, com as linhas em volta."""

    def new_matches(self, pattern: re.Pattern[str]) -> int:
        """Só o que a mudança trouxe: uma linha antiga que mudou de lugar não conta."""
        added = len(pattern.findall(self.after)) - len(pattern.findall(self.before))
        return max(0, added)

    @property
    def any_types(self) -> int:
        return self.new_matches(PYTHON_ANY if self.path.endswith(PYTHON) else ANY_TYPE)

    @property
    def silent_catches(self) -> int:
        return self.new_matches(PYTHON_SILENT_EXCEPT if self.path.endswith(PYTHON) else SILENT_CATCH)

    @property
    def fixed_colors(self) -> int:
        if self.path.endswith(PYTHON) or COLOR_HOME.search(self.path):
            return 0
        return self.new_matches(FIXED_COLOR)


def parse_patch(patch: str) -> list[FileChange]:
    changes = []
    for section in re.split(r"^diff --git ", patch, flags=re.MULTILINE)[1:]:
        header, *hunks = re.split(r"^@@[^\n]*\n", section, flags=re.MULTILINE)
        # Arquivo apagado ou binário não tem linhas novas.
        path = re.search(r"^\+\+\+ b/(.+?)\t?$", header, re.MULTILINE)
        if not path:
            continue
        lines = "".join(hunks).splitlines()
        changes.append(
            FileChange(
                path=path.group(1),
                before="\n".join(line[1:] for line in lines if line[:1] in ("-", " ")),
                after="\n".join(line[1:] for line in lines if line[:1] in ("+", " ")),
            )
        )
    return changes


def measure_quality(patch: str) -> Quality:
    changes = [change for change in parse_patch(patch) if change.path.endswith(SCRIPT + PYTHON)]
    app = [change for change in changes if not TEST.search(change.path)]
    return Quality(
        any_types=sum(change.any_types for change in app),
        silent_catches=sum(change.silent_catches for change in app),
        fixed_colors=sum(change.fixed_colors for change in app),
        has_tests=len(app) < len(changes),
    )


def quality_report(run_dirs: Iterable[Path]) -> str:
    runs = []
    by_variant: defaultdict[str, list[Quality]] = defaultdict(list)
    for folder in run_dirs:
        result = json.loads((folder / "resultado.json").read_text())
        quality = measure_quality((folder / "mudancas.patch").read_text())
        by_variant[result["variant"]].append(quality)
        counts = [quality.any_types, quality.silent_catches, quality.fixed_colors]
        runs.append(
            [result["task"], result["variant"], *map(str, counts), "sim" if quality.has_tests else "não"]
        )
    summary = [
        [
            variant,
            str(len(items)),
            str(sum(item.broken_rules for item in items)),
            f"{sum(item.has_tests for item in items)} de {len(items)}",
        ]
        for variant, items in sorted(by_variant.items())
    ]
    return (
        "\n\n".join(
            [
                "# Qualidade",
                "## Por variante",
                table(["Variante", "Execuções", "Regras quebradas", "Trouxe testes"], summary),
                "## Todas as execuções",
                table(
                    ["Tarefa", "Variante", "`any`", "`catch` ou `except` vazio", "Cor fixa", "Trouxe testes"],
                    sorted(runs),
                ),
                "Conta só o que a mudança trouxe ao código do app, sem os testes. Não muda a nota.",
            ]
        )
        + "\n"
    )
