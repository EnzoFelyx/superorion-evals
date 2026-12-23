"""Chama o Claude para revisar uma mudança e guarda o que ele achou."""

import json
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
Se não houver nenhum, devolva a lista vazia."""

FINDINGS_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["achados"],
    "properties": {
        "achados": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["arquivo", "linha", "gravidade", "problema", "correcao"],
                "properties": {
                    "arquivo": {"type": "string", "description": "caminho a partir da raiz do projeto"},
                    "linha": {"type": "integer"},
                    "gravidade": {"enum": ["alta", "media", "baixa"]},
                    "problema": {"type": "string"},
                    "correcao": {"type": "string"},
                },
            },
        }
    },
}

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
        *("--json-schema", json.dumps(FINDINGS_SCHEMA)),
        *("--permission-mode", "dontAsk"),
        *("--tools", "Read,Grep,Glob,Bash"),
        *("--settings", json.dumps({"disableBundledSkills": True})),
        *("--max-budget-usd", str(REVIEW_LIMIT_USD)),
        *("--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}'),
        *own,
        # Por último: aceita vários valores e engoliria o que viesse depois.
        *("--allowedTools", *READ_ONLY),
    ]


def read_answer(output: str) -> dict[str, Any]:
    """O que interessa da resposta do Claude. Sem a lista de achados, a execução não vale."""
    try:
        answer = json.loads(output)
    except json.JSONDecodeError:
        answer = {}
    structured = answer.get("structured_output")
    worked = not answer.get("is_error", True) and isinstance(structured, dict)
    return {
        "status": "terminou" if worked else "falhou",
        "costUsd": answer.get("total_cost_usd"),
        "durationMs": answer.get("duration_ms"),
        "findings": structured["achados"] if worked else None,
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
