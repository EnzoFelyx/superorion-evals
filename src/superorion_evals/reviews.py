"""Uma revisão: uma mudança real de um projeto meu, com ou sem um defeito que eu plantei nela."""

import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from superorion_evals.workspace import AUTHOR, run

# O revisor vê só o código da mudança: os testes dela acusariam o defeito, e os textos o explicariam.
HIDDEN_FROM_REVIEW = (
    ":!*.test.*",
    ":!*__tests__*",
    ":!*.md",
    ":!docs",
    ":!*.lock",
    ":!*package-lock.json",
    ":!*.png",
)


@dataclass(frozen=True)
class Defect:
    file: str
    kind: str
    swaps: tuple[tuple[str, str], ...]
    """Trocas no código da mudança: o trecho certo e o que entra no lugar."""
    description: str
    scenario: str
    clues: tuple[re.Pattern[str], ...]
    """Um achado só conta se citar uma destas. Sem acento e em minúsculas."""


@dataclass(frozen=True)
class Review:
    id: str
    repo_url: str
    repo: Path
    commit: str
    app: str
    """Pasta do package.json."""
    defect: Defect | None
    """None: mudança sem defeito plantado, para medir alarme falso."""


def load_review(file: Path, repos: Path) -> Review:
    data = json.loads(file.read_text())
    if data["id"] != file.stem:
        raise ValueError(f"o id {data['id']} não é o nome do arquivo {file.name}")
    planted = data["defeito"]
    defect = planted and Defect(
        file=planted["arquivo"],
        kind=planted["tipo"],
        swaps=tuple((swap["de"], swap["para"]) for swap in planted["trocas"]),
        description=planted["descricao"],
        scenario=planted["cenario"],
        clues=tuple(re.compile(clue, re.DOTALL) for clue in planted["pistas"]),
    )
    url = data["repositorio"]
    name = url.removesuffix(".git").rsplit("/", 1)[-1].lower()
    return Review(data["id"], url, repos / name, data["commit"], data["app"], defect)


def load_reviews(root: Path, only: list[str] | None = None) -> list[Review]:
    reviews = [load_review(file, root / "repos") for file in sorted((root / "revisoes").glob("*.json"))]
    if only is None:
        return reviews
    unknown = set(only) - {review.id for review in reviews}
    if unknown:
        raise ValueError(f"revisão desconhecida: {', '.join(sorted(unknown))}")
    return [review for review in reviews if review.id in only]


def plant(text: str, defect: Defect) -> str:
    for right, wrong in defect.swaps:
        if text.count(right) != 1:
            raise ValueError(f"o trecho a trocar em {defect.file} aparece {text.count(right)} vezes, e não 1")
        text = text.replace(right, wrong)
    return text


def build_copy(review: Review, folder: Path, *, with_defect: bool = True) -> None:
    """Monta o projeto antes da mudança, num repositório novo, com a mudança ainda por commitar."""
    if not review.repo.exists():
        review.repo.parent.mkdir(parents=True, exist_ok=True)
        run("git", "clone", "--quiet", review.repo_url, str(review.repo), cwd=review.repo.parent)
    folder.mkdir(parents=True)
    before = f"{review.commit}^"
    archive = folder / "base.tar"
    run("git", "archive", "--format=tar", "-o", str(archive), before, cwd=review.repo)
    run("tar", "-xf", archive.name, cwd=folder)
    archive.unlink()
    run("git", "init", "--quiet", cwd=folder)
    run("git", "add", "--all", cwd=folder)
    run("git", *AUTHOR, "commit", "--quiet", "-m", "base", cwd=folder)
    patch = run(
        "git", "diff", "--binary", before, review.commit, "--", ".", *HIDDEN_FROM_REVIEW, cwd=review.repo
    )
    run("git", "apply", "--whitespace=nowarn", "-", cwd=folder, stdin=patch)
    if review.defect and with_defect:
        file = folder / review.defect.file
        file.write_text(plant(file.read_text(), review.defect))
    # Arquivo novo só aparece no `git diff` depois disto; o conteúdo continua sem commit.
    run("git", "add", "--intent-to-add", "--all", cwd=folder)


def link_dependencies(review: Review, folder: Path, store: Path) -> None:
    """Instala as dependências uma vez por arquivo de trava e liga os mesmos arquivos em cada cópia."""
    app = folder / review.app
    lock = next(file for file in (app / "yarn.lock", app / "package-lock.json") if file.exists())
    saved = store / run("git", "hash-object", str(lock), cwd=folder).strip()
    if not saved.exists():
        install = (
            "npm ci"
            if lock.name == "package-lock.json"
            else "npx --yes yarn@1.22.22 install --frozen-lockfile"
        )
        run("sh", "-c", install, cwd=app)
        store.mkdir(parents=True, exist_ok=True)
        (app / "node_modules").rename(saved)
    shutil.copytree(saved, app / "node_modules", copy_function=os.link, symlinks=True)
    # A Expo gera este arquivo ao abrir o app, e o git o ignora: sem ele, os tipos falham.
    (app / "expo-env.d.ts").write_text('/// <reference types="expo/types" />\n')
