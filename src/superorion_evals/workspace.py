"""Cópia limpa de um projeto, no commit de partida, para medir uma solução de cada vez."""

import shutil
import subprocess
from pathlib import Path

from superorion_evals.tasks import Task

# O `todo.md` é o arquivo de trabalho do SuperOrion: existe na cópia dele, mas não no projeto.
IGNORED_IN_PATCH = "todo.md"
# Em qualquer pasta: num monorepo, o package.json não fica na raiz.
DEPENDENCY_FILES = tuple(
    f":(glob)**/{name}"
    for name in ("package.json", "package-lock.json", "yarn.lock", "pyproject.toml", "uv.lock")
)
AUTHOR = ("-c", "user.name=evals", "-c", "user.email=evals@localhost", "-c", "commit.gpgsign=false")


def run(*args: str, cwd: Path, stdin: str | None = None) -> str:
    done = subprocess.run(args, cwd=cwd, input=stdin, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(
            f"{' '.join(args)} falhou em {cwd.name}:\n{done.stderr.strip() or done.stdout.strip()}"
        )
    return done.stdout


def ensure_clone(task: Task) -> None:
    if not task.repo.exists():
        task.repo.parent.mkdir(parents=True, exist_ok=True)
        run("git", "clone", "--quiet", task.repo_url, str(task.repo), cwd=task.repo.parent)


class Workspace:
    """A instalação das dependências é cara, então a cópia é reusada e volta ao começo a cada medição."""

    def __init__(self, task: Task, copies: Path) -> None:
        self.task = task
        self.dir = copies / task.id

    def prepare(self) -> None:
        ready = self.dir / ".git" / "pronta"
        if ready.exists():
            return
        shutil.rmtree(self.dir, ignore_errors=True)
        self.dir.mkdir(parents=True)
        ensure_clone(self.task)
        archive = self.dir / "base.tar"
        run("git", "archive", "--format=tar", "-o", str(archive), self.task.base, cwd=self.task.repo)
        run("tar", "-xf", archive.name, cwd=self.dir)
        archive.unlink()
        run("git", "init", "--quiet", cwd=self.dir)
        run("git", "add", "--all", cwd=self.dir)
        run("git", *AUTHOR, "commit", "--quiet", "-m", "base", cwd=self.dir)
        self._install()
        ready.touch()

    def reset(self) -> None:
        run("git", "reset", "--quiet", "--hard", cwd=self.dir)
        run("git", "clean", "--quiet", "-fd", cwd=self.dir)

    def apply(self, patch: str) -> None:
        """Aplica as mudanças do agente. Se elas trocaram dependências, instala de novo."""
        if not patch.strip():
            return
        run(
            "git",
            "apply",
            "--whitespace=nowarn",
            f"--exclude={IGNORED_IN_PATCH}",
            "-",
            cwd=self.dir,
            stdin=patch,
        )
        if run("git", "status", "--porcelain", "--", *DEPENDENCY_FILES, cwd=self.dir):
            (self.dir / ".git" / "pronta").unlink(
                missing_ok=True
            )  # a próxima medição parte de uma cópia nova
            self._install()

    def solution_patch(self) -> str:
        """A mudança real, sem os testes que vieram junto com ela."""
        commits = (f"{self.task.base}..{self.task.solution}",)
        return run("git", "diff", "--binary", *commits, "--", ".", ":!*.test.*", ":!docs", cwd=self.task.repo)

    def _install(self) -> None:
        for command in (*self.task.setup, *self.task.grader_setup):
            run("sh", "-c", command, cwd=self.dir)
