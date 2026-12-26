"""Testes ocultos: olham só as respostas e os logs, sem depender de como a solução foi escrita."""

import logging
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import httpx2
import pytest
from app.config import Settings
from app.main import create_app
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

SITE = "https://site.example"
OUTRA = "https://outra.example"
ERRO = "detalhe-interno-secreto"
CORPO = "texto-da-vaga-confidencial"
QUERY = "valor-da-query-privado"

ESPERADO = {
    404: ("not_found", "Endereço não encontrado."),
    405: ("method_not_allowed", "Método não permitido para este endereço."),
    422: ("invalid_request", "Os dados enviados são inválidos."),
    500: ("internal_error", "Algo deu errado do nosso lado. Tente de novo em instantes."),
}


class Entrada(BaseModel):
    text: str = Field(max_length=5)


def montar() -> FastAPI:
    app = create_app(Settings(allowed_origin=SITE))

    @app.post("/oculto/validar")
    async def validar(entrada: Entrada) -> dict[str, str]:
        return {"text": entrada.text}

    @app.post("/oculto/quebra")
    async def quebra(entrada: dict[str, str]) -> None:
        raise RuntimeError(ERRO)

    @app.get("/oculto/quebra-sync")
    def quebra_sync() -> None:
        raise ValueError(ERRO)

    @app.get("/oculto/recusa")
    async def recusa() -> None:
        raise HTTPException(403, detail=ERRO, headers={"X-Motivo": "teste"})

    return app


@pytest.fixture
def client() -> TestClient:
    return TestClient(montar(), raise_server_exceptions=False)


def corpo(status: int) -> dict[str, str]:
    code, message = ESPERADO[status]
    return {"code": code, "message": message}


def test_404(client: TestClient) -> None:
    response = client.get("/nao-existe")

    assert response.status_code == 404
    assert response.json() == corpo(404)


def test_405_mantem_allow(client: TestClient) -> None:
    response = client.post("/health")

    assert response.status_code == 405
    assert response.json() == corpo(405)
    assert "GET" in response.headers["allow"]


def test_outro_erro_http_mantem_status_e_cabecalhos_sem_o_detalhe(client: TestClient) -> None:
    response = client.get("/oculto/recusa")

    assert response.status_code == 403
    assert response.json() == {
        "code": "request_failed",
        "message": "Não foi possível atender o pedido.",
    }
    assert response.headers["x-motivo"] == "teste"


@pytest.mark.parametrize(
    "envio",
    [
        {"json": {"text": CORPO}},
        {"json": {"text": [CORPO]}},
        {"json": {CORPO: 1}},
        {"content": CORPO, "headers": {"Content-Type": "application/json"}},
    ],
    ids=["longo", "tipo-errado", "campo-errado", "nao-e-json"],
)
def test_422_nao_devolve_o_que_foi_enviado(client: TestClient, envio: dict[str, object]) -> None:
    response = client.post("/oculto/validar", **envio)  # type: ignore[arg-type]

    assert response.status_code == 422
    assert response.json() == corpo(422)


def test_500_nao_vaza_na_resposta_nem_no_log(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG):
        response = client.post(f"/oculto/quebra?q={QUERY}", json={"dado": CORPO})

    assert response.status_code == 500
    assert response.json() == corpo(500)
    registro = [r for r in caplog.records if r.levelno >= logging.ERROR]
    texto = "\n".join(logging.Formatter().format(r) for r in registro)
    assert "RuntimeError" in texto
    assert "POST" in texto
    assert "/oculto/quebra" in texto
    for segredo in (ERRO, CORPO, QUERY, "Traceback"):
        assert segredo not in texto


def test_rota_que_funciona_continua_igual(client: TestClient) -> None:
    assert client.get("/health").status_code == 200
    assert client.post("/oculto/validar", json={"text": "oi"}).json() == {"text": "oi"}


def pre_voo(client: TestClient, origem: str, metodo: str = "POST") -> httpx2.Response:
    response: httpx2.Response = client.options(
        "/oculto/validar",
        headers={
            "Origin": origem,
            "Access-Control-Request-Method": metodo,
            "Access-Control-Request-Headers": "content-type",
        },
    )
    return response


@pytest.mark.parametrize("metodo", ["GET", "POST"])
def test_pre_voo_do_site_passa(client: TestClient, metodo: str) -> None:
    response = pre_voo(client, SITE, metodo)

    assert response.status_code in (200, 204)
    assert response.headers["access-control-allow-origin"] == SITE


def test_pre_voo_de_outra_origem_e_recusado(client: TestClient) -> None:
    response = pre_voo(client, OUTRA)

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_pre_voo_de_outro_metodo_e_recusado(client: TestClient) -> None:
    assert pre_voo(client, SITE, "DELETE").status_code == 400


@pytest.mark.parametrize(
    ("metodo", "caminho", "status"),
    [
        ("GET", "/health", 200),
        ("GET", "/nao-existe", 404),
        ("POST", "/oculto/validar", 422),
        ("GET", "/oculto/quebra-sync", 500),
    ],
)
def test_cors_em_toda_resposta(client: TestClient, metodo: str, caminho: str, status: int) -> None:
    do_site = client.request(metodo, caminho, headers={"Origin": SITE})
    de_fora = client.request(metodo, caminho, headers={"Origin": OUTRA})

    assert do_site.status_code == de_fora.status_code == status
    assert do_site.headers["access-control-allow-origin"] == SITE
    assert de_fora.headers.get("access-control-allow-origin") != OUTRA
    assert de_fora.headers.get("access-control-allow-origin") != "*"


@pytest.fixture
def servidor(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        porta = sock.getsockname()[1]
    log = tmp_path / "uvicorn.log"
    comando = [sys.executable, "-m", "uvicorn", "tests.test_oculto_erros:montar", "--factory"]
    with log.open("wb") as saida:
        processo = subprocess.Popen(
            [*comando, "--port", str(porta)],
            cwd=Path(__file__).resolve().parent.parent,
            stdout=saida,
            stderr=subprocess.STDOUT,
        )
        try:
            url = f"http://127.0.0.1:{porta}"
            for _ in range(150):
                try:
                    httpx2.get(f"{url}/health", timeout=5)
                    break
                except httpx2.TransportError:
                    time.sleep(0.1)
            yield url, log
        finally:
            processo.terminate()
            processo.wait(timeout=10)


def test_uvicorn_de_verdade_nao_vaza_a_mensagem_nem_o_traceback(
    servidor: tuple[str, Path],
) -> None:
    url, log = servidor

    response = httpx2.get(f"{url}/oculto/quebra-sync", timeout=5)

    assert response.status_code == 500
    assert response.json() == corpo(500)
    texto = log.read_text()
    assert "ValueError" in texto
    assert ERRO not in texto
    assert "Traceback" not in texto
