"""Chama o Claude para revisar uma mudança e guarda o que ele achou."""

import json
import re
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from superorion_evals.reviews import Review, build_copy

# revisor: o agente do SuperOrion. simples: o Claude Code com as mesmas ferramentas e sem as minhas regras.
REVIEW_VARIANTS = ("revisor", "simples")
REVIEW_LIMIT_USD = 1.0
TIMEOUT_S = 15 * 60
MODEL = "sonnet"

# O mesmo pedido para os dois: a diferença medida é só a do agente.
PROMPT = """Revise a mudança deste projeto que ainda não foi commitada (veja com `git diff`).
É só revisão: não edite nada. Os testes da mudança ficaram de fora de propósito: não aponte a falta deles.
Liste cada problema que você confirmou lendo o código, do mais grave ao menos.

Termine a resposta com um bloco ```json com esta lista, no lugar de qualquer outro formato de saída.
Se não houver nenhum problema, a lista é [].
[{"arquivo": "caminho/a/partir/da/raiz.ts", "linha": 1, "gravidade": "alta, media ou baixa",
  "problema": "o que está errado e o que acontece", "correcao": "o que fazer"}]"""

JSON_BLOCK = re.compile(r"```json\s*\n(.*?)\n\s*```", re.DOTALL)
FIELDS = {"arquivo": str, "linha": int, "gravidade": str, "problema": str, "correcao": str}

# Read, Grep e Glob ficam de fora: na pasta da cópia já valem, e liberados aqui valeriam no disco inteiro,
# onde está o gabarito.
READ_ONLY = (
    *(f"Bash({command} *)" for command in ("git diff", "git status", "git show", "grep", "ls", "cat")),
    "Bash(git diff)",
    "Bash(git status)",
)


def claude_command(variant: str, agents_dir: Path) -> list[str]:
    if variant == "revisor":
        # O agente lê as referências do SuperOrion, que ficam ao lado da pasta de agentes.
        own = ["--agent", "revisor", "--add-dir", str(agents_dir.resolve().parent)]
    else:
        own = ["--setting-sources", "project"]
    return [
        "claude",
        "-p",
        *("--model", MODEL),
        *("--output-format", "json"),
        *("--permission-mode", "dontAsk"),
        *("--tools", "Read,Grep,Glob,Bash"),
        *("--settings", json.dumps({"disableBundledSkills": True})),
        *("--max-budget-usd", str(REVIEW_LIMIT_USD)),
        *("--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}'),
        *own,
        # Por último: aceita vários valores e engoliria o que viesse depois.
        *("--allowedTools", *READ_ONLY),
    ]


def parse_findings(text: str) -> list[dict[str, Any]] | None:
    """A lista do último bloco JSON da resposta, ou None se ela não veio inteira."""
    blocks = JSON_BLOCK.findall(text)
    try:
        findings = json.loads(blocks[-1]) if blocks else None
    except json.JSONDecodeError:
        return None
    if not isinstance(findings, list):
        return None
    valid = all(
        isinstance(item, dict) and all(isinstance(item.get(name), kind) for name, kind in FIELDS.items())
        for item in findings
    )
    return findings if valid else None


def read_answer(output: str) -> dict[str, Any]:
    """O que interessa da resposta do Claude. Sem a lista de achados, a execução não vale."""
    try:
        answer = json.loads(output)
    except json.JSONDecodeError:
        answer = {}
    text = answer.get("result") or ""
    findings = None if answer.get("is_error", True) else parse_findings(text)
    return {
        "status": "falhou" if findings is None else "terminou",
        "costUsd": answer.get("total_cost_usd"),
        "durationMs": answer.get("duration_ms"),
        "findings": findings,
        # Guardada inteira: se a lista não vier no formato, a revisão ainda pode ser lida.
        "text": text,
    }


def execute_review(review: Review, variant: str, output: Path) -> None:
    agents_dir = Path.home() / ".claude" / "agents"
    # Fora da pasta do usuário: dentro dela, o Claude leria as minhas regras também na variante simples.
    with tempfile.TemporaryDirectory(prefix="revisao-", ignore_cleanup_errors=True) as work:
        copy = Path(work).resolve() / "projeto"
        build_copy(review, copy)
        try:
            done = subprocess.run(
                claude_command(variant, agents_dir),
                cwd=copy,
                input=PROMPT,
                capture_output=True,
                text=True,
                timeout=TIMEOUT_S,
            )
            result = read_answer(done.stdout)
            error = done.stderr.strip()
        except subprocess.TimeoutExpired:
            result, error = read_answer(""), "passou do tempo"
    folder = output / review.id / f"{variant}-{datetime.now(UTC):%Y-%m-%dT%H-%M-%S}"
    folder.mkdir(parents=True)
    record = {"review": review.id, "variant": variant, "model": MODEL, **result}
    (folder / "resultado.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    found = "sem resposta" if result["findings"] is None else f"{len(result['findings'])} achado(s)"
    print(f"{review.id} ({variant}): {found}{f'. {error}' if result['findings'] is None else ''}")
