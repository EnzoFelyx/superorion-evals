"""Diz se uma solução está certa, com testes que o agente nunca viu."""

import json
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

from superorion_evals.tasks import Task
from superorion_evals.workspace import IGNORED_IN_PATCH, Workspace

TEST_TIMEOUT_S = 300
FINISHED = "terminou"
# Testes e documentação do próprio agente não são mudança fora do escopo.
ALWAYS_IN_SCOPE = ("*.md", "*.test.ts", "*.test.tsx", "*/__tests__/*", "tests/*")
# O `test` do projeto fica de fora: ele inclui os testes que o próprio agente escreveu.
REQUIRED_CHECKS = ("lint", "typecheck")
WEB_TOOLS = ("WebFetch", "WebSearch")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


@dataclass(frozen=True)
class HiddenResult:
    passed: int
    failed: int

    @property
    def ok(self) -> bool:
        return self.passed > 0 and self.failed == 0


@dataclass(frozen=True)
class Grade:
    """A nota de uma execução: só números e nomes, sem código, pedido ou caminho do computador."""

    run: str
    task: str
    variant: str
    model: str
    correct: bool
    status: str
    hidden_passed: int
    hidden_failed: int
    checks: dict[str, bool]
    cost_usd: float | None
    duration_s: float
    out_of_scope: tuple[str, ...]
    web_uses: int | None
    """Buscas na web: a solução é pública, então uma busca pede uma leitura da execução. None sem rastro."""

    def to_json(self) -> dict[str, Any]:
        return asdict(self)


def parse_jest(output: str) -> HiddenResult:
    """Lê a linha `Tests: 1 failed, 2 passed, 3 total`. Sem ela, os testes nem rodaram: conta como falha."""
    summary = re.search(r"^Tests:.*$", ANSI.sub("", output), re.MULTILINE)
    found = {
        kind: int(count)
        for count, kind in re.findall(r"(\d+) (failed|passed)", summary.group() if summary else "")
    }
    if not found:
        return HiddenResult(passed=0, failed=1)
    return HiddenResult(passed=found.get("passed", 0), failed=found.get("failed", 0))


def parse_pytest(output: str) -> HiddenResult:
    """Lê a última linha do pytest: `1 failed, 2 passed in 3.21s`. Erro de coleta conta como falha."""
    lines = re.findall(r"^=*\s*(\d+ \w+.* in [\d.]+s.*)$", ANSI.sub("", output), re.MULTILINE)
    found = {
        kind.removesuffix("s"): int(count)
        for count, kind in re.findall(r"(\d+) (failed|passed|errors?)", lines[-1] if lines else "")
    }
    if not found:
        return HiddenResult(passed=0, failed=1)
    return HiddenResult(found.get("passed", 0), found.get("failed", 0) + found.get("error", 0))


def run_hidden_tests(workspace: Workspace) -> HiddenResult:
    """Os testes ocultos entram depois da solução, por cima dela: o agente não consegue trocá-los."""
    task = workspace.task
    target = workspace.dir / task.hidden_dir
    target.mkdir(parents=True, exist_ok=True)
    for file in task.hidden_tests:
        shutil.copy(file, target / file.name)
    try:
        done = subprocess.run(
            ["sh", "-c", task.command],
            cwd=workspace.dir,
            capture_output=True,
            text=True,
            timeout=TEST_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        return HiddenResult(passed=0, failed=1)
    parse = parse_pytest if "pytest" in task.command else parse_jest
    result = parse(done.stdout + done.stderr)
    # Teste verde com o comando saindo com erro (arquivo que não carregou, por exemplo) não é acerto.
    if done.returncode != 0 and result.failed == 0:
        return HiddenResult(passed=result.passed, failed=1)
    return result


def outside_scope(changed: list[str], task: Task) -> tuple[str, ...]:
    allowed = (*task.scope, *ALWAYS_IN_SCOPE, IGNORED_IN_PATCH)
    return tuple(path for path in changed if not any(fnmatch(path, pattern) for pattern in allowed))


def count_web_uses(trace: str) -> int | None:
    """Conta no rastro as ferramentas de web, do principal e dos agentes."""
    spans = [
        span
        for resource in json.loads(trace)["resourceSpans"]
        for scope in resource["scopeSpans"]
        for span in scope["spans"]
    ]
    if not spans:
        return None
    names = [
        attribute["value"].get("stringValue")
        for span in spans
        if span["name"] == "claude_code.tool"
        for attribute in span["attributes"]
        if attribute["key"] == "tool_name_safe"
    ]
    return sum(name in WEB_TOOLS for name in names)


def required_checks(checks: list[dict[str, Any]]) -> dict[str, bool]:
    """Num monorepo, o orion escreve a pasta junto do nome: `lint (mobile/Pinny)`."""
    return {
        check["script"]: check["ok"] for check in checks if check["script"].split(" ")[0] in REQUIRED_CHECKS
    }


def grade_run(run_dir: Path, workspace: Workspace) -> Grade:
    """`run_dir` é uma pasta gravada pelo `orion avaliar`, com `resultado.json` e `mudancas.patch`."""
    result = json.loads((run_dir / "resultado.json").read_text())
    if result["base"] != workspace.task.base:
        raise ValueError(f"{run_dir.name} partiu de outro commit")
    workspace.prepare()
    workspace.reset()
    workspace.apply((run_dir / "mudancas.patch").read_text())
    hidden = run_hidden_tests(workspace)
    workspace.reset()

    checks = required_checks(result["checks"])
    return Grade(
        run=run_dir.name,
        task=result["task"],
        variant=result["variant"],
        model=result["model"],
        correct=result["status"] == FINISHED and hidden.ok and all(checks.values()),
        status=result["status"],
        hidden_passed=hidden.passed,
        hidden_failed=hidden.failed,
        checks=checks,
        cost_usd=result["costUsd"],
        duration_s=result["durationMs"] / 1000,
        out_of_scope=outside_scope(result["changedPaths"], workspace.task),
        web_uses=count_web_uses((run_dir / "rastro.otlp.json").read_text()),
    )
