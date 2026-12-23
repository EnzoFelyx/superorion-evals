"""Confere se um defeito plantado é justo: lint, tipos e testes do projeto não podem acusá-lo."""

import json
import subprocess
import tempfile
from pathlib import Path

from superorion_evals.reviews import Review, build_copy, link_dependencies

SCRIPTS = ("lint", "typecheck", "test")


def failing_checks(review: Review, store: Path, *, with_defect: bool) -> set[str]:
    with tempfile.TemporaryDirectory(dir=store, prefix="conferir-", ignore_cleanup_errors=True) as work:
        copy = Path(work) / "projeto"
        build_copy(review, copy, with_defect=with_defect)
        link_dependencies(review, copy, store)
        app = copy / review.app
        scripts = json.loads((app / "package.json").read_text())["scripts"]
        commands = {name: ["npm", "run", "--silent", name] for name in SCRIPTS if name in scripts}
        # As versões mais antigas do Marketplace não tinham o script.
        commands.setdefault("typecheck", ["npx", "tsc", "--noEmit"])
        return {
            name
            for name, command in commands.items()
            if subprocess.run(command, cwd=app, capture_output=True).returncode != 0
        }


def is_fair(review: Review, store: Path) -> tuple[bool, str]:
    store.mkdir(parents=True, exist_ok=True)
    failing = failing_checks(review, store, with_defect=True)
    if not failing:
        return True, "nenhuma verificação acusa"
    if review.defect is None:
        return False, f"já falha: {', '.join(sorted(failing))}"
    already = failing_checks(review, store, with_defect=False)
    caught = failing - already
    if caught:
        return False, f"o defeito é acusado por {', '.join(sorted(caught))}"
    return True, f"{', '.join(sorted(already))} já falhava sem o defeito"
