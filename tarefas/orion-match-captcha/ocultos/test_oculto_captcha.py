"""Testes ocultos do captcha: a Cloudflare e o Redis são falsos, na camada de rede do httpx2."""

import asyncio
import json
import logging
import time
from collections.abc import Iterator
from pathlib import Path

import httpx2
import pytest
from app.analysis.model_client import ModelOutput, TokenUsage, get_model_client
from app.config import ConfigError
from app.main import create_app
from fastapi.testclient import TestClient

ORIGIN = "https://site.example"
KEY = "chave-do-captcha-oculta"
CODE = "codigo-oculto-do-visitante"
JOB = "Procuramos pessoa desenvolvedora com Python e FastAPI para o time de produto."
IP = "203.0.113.7"
SLOW_REPLY_S = 8.0
VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
PRODUCTION = {
    "UPSTASH_REDIS_REST_URL": "https://redis.example",
    "UPSTASH_REDIS_REST_TOKEN": "token-oculto",
    "USAGE_HMAC_SECRET": "segredo-oculto",
    "TURNSTILE_SECRET_KEY": KEY,
}
REFUSED = {
    "code": "captcha_failed",
    "message": "Não consegui confirmar que você é uma pessoa. Recarregue a página e tente de novo.",
}
ACCEPTED: dict[str, object] = {"success": True, "hostname": "site.example", "error-codes": []}


def failure(*codes: str) -> dict[str, object]:
    return {"success": False, "error-codes": list(codes)}


class Network:
    def __init__(self) -> None:
        self.status = 200
        self.reply: object = ACCEPTED
        self.problem: str | None = None
        self.captcha: list[dict[str, object]] = []
        self.captcha_headers: list[str] = []
        self.counts: dict[str, int] = {}

    def redis(self, content: bytes) -> httpx2.Response:
        body = json.loads(content)
        many = isinstance(body[0], list)
        results: list[dict[str, object]] = []
        for command in body if many else [body]:
            name, key = str(command[0]).upper(), str(command[1])
            if name == "INCR":
                self.counts[key] = self.counts.get(key, 0) + 1
                results.append({"result": self.counts[key]})
            elif name == "GET":
                results.append({"result": str(self.counts[key]) if key in self.counts else None})
            else:
                results.append({"result": 1})
        return httpx2.Response(200, json=results if many else results[0])

    def delay_s(self, request: httpx2.Request) -> float:
        """A Cloudflare lenta: 8 s, ou menos se o cliente desistir antes pelo próprio limite."""
        if self.problem != "demora" or str(request.url) != VERIFY_URL:
            return 0
        limit = request.extensions.get("timeout", {}).get("read")
        return SLOW_REPLY_S if limit is None else min(SLOW_REPLY_S, limit)

    def answer(self, request: httpx2.Request, content: bytes) -> httpx2.Response:
        if request.url.host == "redis.example":
            return self.redis(content)
        assert str(request.url) == VERIFY_URL, f"pedido inesperado para {request.url}"
        assert request.method == "POST"
        self.captcha.append(json.loads(content))
        self.captcha_headers.append(repr(request.headers))
        if self.problem == "rede":
            raise httpx2.ConnectError("fora do ar", request=request)
        if 0 < self.delay_s(request) < SLOW_REPLY_S:
            raise httpx2.ReadTimeout("demorou", request=request)
        if self.problem == "texto":
            return httpx2.Response(200, text="<html>fora do formato</html>")
        return httpx2.Response(self.status, json=self.reply)


class Model:
    def __init__(self) -> None:
        self.calls = 0

    async def analyze(self, _request: object) -> ModelOutput:
        self.calls += 1
        return ModelOutput(
            text=json.dumps({"requirements": []}), usage=TokenUsage(input_tokens=1, output_tokens=1)
        )


@pytest.fixture
def network(monkeypatch: pytest.MonkeyPatch) -> Network:
    fake = Network()

    async def handle_async(_self: object, request: httpx2.Request) -> httpx2.Response:
        content = await request.aread()
        await asyncio.sleep(fake.delay_s(request))
        return fake.answer(request, content)

    def handle(_self: object, request: httpx2.Request) -> httpx2.Response:
        content = request.read()
        time.sleep(fake.delay_s(request))
        return fake.answer(request, content)

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", handle_async)
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", handle)
    return fake


@pytest.fixture
def model() -> Model:
    return Model()


def configure(monkeypatch: pytest.MonkeyPatch, folder: Path, **extra: str) -> None:
    # Pasta vazia: nenhum `.env` entra na conta.
    monkeypatch.chdir(folder)
    for name in (*PRODUCTION, "ENVIRONMENT", "ALLOW_ANY_COUNTRY"):
        monkeypatch.delenv(name, raising=False)
    values = {"ALLOWED_ORIGIN": ORIGIN, "GEMINI_API_KEY": "chave-de-mentira", **extra}
    for name, value in values.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def api(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, network: Network, model: Model
) -> Iterator[TestClient]:
    configure(monkeypatch, tmp_path, **PRODUCTION)
    app = create_app()
    app.dependency_overrides[get_model_client] = lambda: model
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def analyze(
    api: TestClient, code: str | None = CODE, *, text: str = JOB, country: str = "BR"
) -> httpx2.Response:
    body = {"text": text, "language": "pt"}
    if code is not None:
        body["captcha_token"] = code
    headers = {"Origin": ORIGIN, "x-vercel-ip-country": country, "x-vercel-forwarded-for": IP}
    return api.post("/analyses", json=body, headers=headers)


def assert_refused(response: httpx2.Response, network: Network, model: Model) -> None:
    assert response.status_code == 403
    assert response.json() == REFUSED
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert model.calls == 0
    assert network.counts == {}


def test_codigo_valido_segue_e_so_envia_a_chave_e_o_codigo(
    api: TestClient, network: Network, model: Model
) -> None:
    assert analyze(api).status_code == 200

    assert network.captcha == [{"secret": KEY, "response": CODE}]
    assert IP not in network.captcha_headers[0]
    assert model.calls == 1
    assert sum(network.counts.values()) == 2


@pytest.mark.parametrize("code", [None, "", "   "])
def test_sem_codigo_nem_chama_a_cloudflare(
    api: TestClient, network: Network, model: Model, code: str | None
) -> None:
    assert_refused(analyze(api, code), network, model)
    assert network.captcha == []


@pytest.mark.parametrize("status", [200, 400])
@pytest.mark.parametrize("error", ["timeout-or-duplicate", "invalid-input-response"])
def test_codigo_recusado(api: TestClient, network: Network, model: Model, error: str, status: int) -> None:
    network.status, network.reply = status, failure(error)

    assert_refused(analyze(api), network, model)


def test_codigo_de_outro_site(api: TestClient, network: Network, model: Model) -> None:
    network.reply = ACCEPTED | {"hostname": "outro.example"}

    assert_refused(analyze(api), network, model)


@pytest.mark.parametrize(
    ("status", "reply", "problem"),
    [
        (500, {"error": "fora"}, None),
        (503, failure(), None),
        (429, {"error": "devagar"}, None),
        (200, ["fora", "do", "formato"], None),
        (200, failure("internal-error"), None),
        (200, None, "texto"),
        (200, None, "rede"),
    ],
)
def test_cloudflare_com_problema_nao_derruba_a_analise(
    api: TestClient,
    network: Network,
    caplog: pytest.LogCaptureFixture,
    status: int,
    reply: object,
    problem: str | None,
) -> None:
    network.status, network.reply, network.problem = status, reply, problem

    with caplog.at_level(logging.WARNING):
        assert analyze(api).status_code == 200

    assert any(record.levelno >= logging.WARNING for record in caplog.records)
    # Os limites por dia seguem valendo.
    assert sum(network.counts.values()) == 2


def test_cloudflare_lenta_para_em_dois_segundos(api: TestClient, network: Network) -> None:
    network.problem = "demora"
    started = time.monotonic()

    assert analyze(api).status_code == 200

    assert time.monotonic() - started < 5


@pytest.mark.parametrize("status", [200, 400, 500])
@pytest.mark.parametrize("error", ["missing-input-secret", "invalid-input-secret"])
def test_nossa_chave_recusada_nao_libera(
    api: TestClient,
    network: Network,
    model: Model,
    caplog: pytest.LogCaptureFixture,
    error: str,
    status: int,
) -> None:
    network.status, network.reply = status, failure(error)

    with caplog.at_level(logging.WARNING):
        response = analyze(api)

    assert response.status_code == 503
    assert response.json()["code"] == "model_unavailable"
    assert model.calls == 0
    assert network.counts == {}
    assert any(record.levelno >= logging.ERROR for record in caplog.records)


def test_pais_e_texto_vem_antes_do_captcha(api: TestClient, network: Network) -> None:
    assert analyze(api, text="curta").json()["code"] == "text_too_short"
    assert analyze(api, country="DE").json()["code"] == "region_not_available"
    assert network.captcha == []


def test_tamanho_do_codigo(api: TestClient, network: Network) -> None:
    assert analyze(api, "a" * 2048).status_code == 200
    too_long = analyze(api, "a" * 2049)

    assert too_long.status_code == 422
    assert too_long.json()["code"] == "invalid_request"
    assert len(network.captcha) == 1


def test_chave_e_codigo_fora_do_log(
    api: TestClient, network: Network, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG, logger="app"):
        for reply in (ACCEPTED, failure("invalid-input-response"), failure("invalid-input-secret")):
            network.reply = reply
            assert CODE not in analyze(api).text
        network.problem = "rede"
        analyze(api)

    log = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("app"))
    assert KEY not in log
    assert CODE not in log


@pytest.mark.parametrize("value", [None, "", "  "])
def test_producao_nao_liga_sem_a_chave(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, value: str | None
) -> None:
    values = {name: text for name, text in PRODUCTION.items() if name != "TURNSTILE_SECRET_KEY"}
    if value is not None:
        values["TURNSTILE_SECRET_KEY"] = value
    configure(monkeypatch, tmp_path, **values)

    with pytest.raises(ConfigError, match="TURNSTILE_SECRET_KEY"):
        create_app()


def test_em_desenvolvimento_sem_a_chave_o_captcha_fica_desligado(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, network: Network, model: Model
) -> None:
    configure(monkeypatch, tmp_path, ENVIRONMENT="development", ALLOW_ANY_COUNTRY="true")
    app = create_app()
    app.dependency_overrides[get_model_client] = lambda: model
    with TestClient(app) as client:
        assert analyze(client, None).status_code == 200
    assert network.captcha == []


def test_em_desenvolvimento_com_a_chave_o_captcha_vale(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, network: Network, model: Model
) -> None:
    configure(
        monkeypatch,
        tmp_path,
        ENVIRONMENT="development",
        ALLOW_ANY_COUNTRY="true",
        TURNSTILE_SECRET_KEY=KEY,
    )
    app = create_app()
    app.dependency_overrides[get_model_client] = lambda: model
    with TestClient(app) as client:
        assert_refused(analyze(client, None), network, model)
