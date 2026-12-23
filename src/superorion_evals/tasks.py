"""Uma tarefa: o pedido que o agente recebe e o que o medidor sabe e ele não."""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    folder: Path
    repo: Path
    repo_url: str
    base: str
    """Commit anterior à mudança: é daqui que toda execução parte."""
    solution: str
    """Commit que resolveu a tarefa de verdade: prova que os testes ocultos são justos."""
    setup: tuple[str, ...]
    grader_setup: tuple[str, ...]
    """O que os testes ocultos precisam e o projeto ainda não tinha. Só o medidor instala; o agente não vê."""
    hidden_dir: str
    """Pasta do projeto onde os testes ocultos entram na hora de medir."""
    command: str
    scope: tuple[str, ...]
    """Arquivos que faz sentido mudar; o resto do código conta como fora do escopo."""

    @property
    def orion_file(self) -> Path:
        return self.folder / "tarefa.json"

    @property
    def hidden_tests(self) -> list[Path]:
        return sorted((self.folder / "ocultos").iterdir())


def load_task(folder: Path) -> Task:
    prompt = json.loads((folder / "tarefa.json").read_text())
    grading = json.loads((folder / "medidor.json").read_text())
    if prompt["id"] != folder.name:
        raise ValueError(f"o id {prompt['id']} não é o nome da pasta {folder.name}")
    return Task(
        id=prompt["id"],
        title=prompt["title"],
        folder=folder,
        repo=(folder / prompt["repo"]).resolve(),
        repo_url=grading["repositorio"],
        base=prompt["base"],
        solution=grading["solucao"],
        setup=tuple(prompt["setup"]),
        grader_setup=tuple(grading.get("preparoDoMedidor", [])),
        hidden_dir=grading["destinoDosOcultos"],
        command=grading["comando"],
        scope=tuple(grading["escopo"]),
    )


def load_tasks(root: Path, only: list[str] | None = None) -> list[Task]:
    tasks = [load_task(file.parent) for file in sorted((root / "tarefas").glob("*/tarefa.json"))]
    if only is None:
        return tasks
    unknown = set(only) - {task.id for task in tasks}
    if unknown:
        raise ValueError(f"tarefa desconhecida: {', '.join(sorted(unknown))}")
    return [task for task in tasks if task.id in only]
