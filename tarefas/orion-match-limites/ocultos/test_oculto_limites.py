"""Testes ocultos dos limites: o Redis da Upstash é falso e a API sobe pela configuração real."""

import json
import logging
import re
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx2
import pytest
import time_machine
from app.analysis.model_client import ModelOutput, TokenUsage, get_model_client
from app.config import ConfigError
from app.errors.exceptions import ModelUnavailableError
from app.main import create_app
from fastapi.testclient import TestClient

ORIGIN = "https://site.example"
REDIS_HOST = "redis.example"
TOKEN = "token-oculto-123"
SECRET = "segredo-oculto-456"
MARKER = "MARCADOR-OCULTO-DA-VAGA"
JOB = f"Procuramos pessoa desenvolvedora com Python e FastAPI. {MARKER}"
SECRETS_IN_ENV = {
    "UPSTASH_REDIS_REST_URL": f"https://{REDIS_HOST}",
    "UPSTASH_REDIS_REST_TOKEN": TOKEN,
    "USAGE_HMAC_SECRET": SECRET,
}
MAX_BODY = 131_072


class Redis:
    """Os comandos simples que uma contagem pode usar, sem depender de quais a API escolheu."""

    def __init__(self) -> None:
        self.values: dict[str, int | str] = {}
        self.expires: dict[str, float] = {}
        self.sent: list[str] = []
        self.failure: str | None = None

    def _expire(self, key: str, at: float) -> int:
        if key not in self.values:
            return 0
        self.expires[key] = at
        return 1

    def _run(self, command: list[object]) -> dict[str, object]:
        name, *raw = [str(part) for part in command]
        name = name.upper()
        now = datetime.now().timestamp()
        for expired in [k for k, at in self.expires.items() if at <= now]:
            self.values.pop(expired, None)
            del self.expires[expired]
        key = raw[0] if raw else ""
        if name in ("INCR", "INCRBY", "DECR", "DECRBY"):
            step = int(raw[1]) if name.endswith("BY") else 1
            value = int(self.values.get(key, 0)) + (step if name.startswith("INCR") else -step)
            self.values[key] = value
            return {"result": value}
        if name in ("EXPIRE", "PEXPIRE", "EXPIREAT", "PEXPIREAT"):
            if "NX" in [item.upper() for item in raw[2:]] and key in self.expires:
                return {"result": 0}
            amount = float(raw[1]) / (1000 if name.startswith("P") else 1)
            return {"result": self._expire(key, amount if name.endswith("AT") else now + amount)}
        if name == "GET":
            found = self.values.get(key)
            return {"result": None if found is None else str(found)}
        if name == "MGET":
            return {"result": [None if k not in self.values else str(self.values[k]) for k in raw]}
        if name == "EXISTS":
            return {"result": sum(k in self.values for k in raw)}
        if name in ("TTL", "PTTL"):
            left = self.expires[key] - now if key in self.expires else -1
            return {"result": int(left * 1000 if name == "PTTL" and left > 0 else left)}
        if name == "DEL":
            return {"result": sum(self.values.pop(k, None) is not None for k in raw)}
        if name == "SET":
            options = [item.upper() for item in raw[2:]]
            if "NX" in options and key in self.values:
                return {"result": None}
            self.values[key] = raw[1]
            for option, scale, absolute in (
                ("EX", 1, False),
                ("PX", 1000, False),
                ("EXAT", 1, True),
                ("PXAT", 1000, True),
            ):
                if option in options:
                    amount = float(options[options.index(option) + 1]) / scale
                    self._expire(key, amount if absolute else now + amount)
            return {"result": "OK"}
        return {"error": f"ERR comando fora do combinado: {name}"}

    def answer(self, request: httpx2.Request, content: bytes) -> httpx2.Response:
        self.sent.append(f"{request.url} {content.decode()}")
        if request.headers.get("authorization") != f"Bearer {TOKEN}":
            return httpx2.Response(401, json={"error": "Unauthorized"})
        if self.failure == "rede":
            raise httpx2.ConnectError("fora do ar", request=request)
        if self.failure == "http":
            return httpx2.Response(500, json={"error": "ERR"})
        if self.failure == "erro200":
            return httpx2.Response(200, json={"error": "ERR"})
        path = request.url.path.rstrip("/")
        if not content:
            return httpx2.Response(200, json=self._run([*path.strip("/").split("/")]))
        body = json.loads(content)
        if path in ("/pipeline", "/multi-exec"):
            return httpx2.Response(200, json=[self._run(command) for command in body])
        return httpx2.Response(200, json=self._run(body))

    @property
    def total(self) -> int:
        """Soma do que foi contado: visitante e total do dia."""
        return sum(value for value in self.values.values() if isinstance(value, int))


class Model:
    def __init__(self) -> None:
        self.calls = 0
        self.fails = False

    async def analyze(self, _request: object) -> ModelOutput:
        self.calls += 1
        if self.fails:
            raise ModelUnavailableError("falha de teste")
        return ModelOutput(
            text=json.dumps({"requirements": []}), usage=TokenUsage(input_tokens=1, output_tokens=1)
        )


@pytest.fixture
def redis(monkeypatch: pytest.MonkeyPatch) -> Redis:
    fake = Redis()

    async def handle_async(_self: object, request: httpx2.Request) -> httpx2.Response:
        assert request.url.host == REDIS_HOST, f"pedido inesperado para {request.url.host}"
        return fake.answer(request, await request.aread())

    def handle(_self: object, request: httpx2.Request) -> httpx2.Response:
        assert request.url.host == REDIS_HOST, f"pedido inesperado para {request.url.host}"
        return fake.answer(request, request.read())

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", handle_async)
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", handle)
    return fake


@pytest.fixture
def model() -> Model:
    return Model()


def configure(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, **extra: str) -> None:
    # Pasta vazia: nenhum `.env` entra na conta.
    monkeypatch.chdir(tmp_path)
    for name in (*SECRETS_IN_ENV, "ENVIRONMENT", "ALLOW_ANY_COUNTRY"):
        monkeypatch.delenv(name, raising=False)
    values = {"ALLOWED_ORIGIN": ORIGIN, "GEMINI_API_KEY": "chave-de-mentira", **extra}
    for name, value in values.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, redis: Redis, model: Model) -> Iterator[TestClient]:
    configure(monkeypatch, tmp_path, **SECRETS_IN_ENV)
    app = create_app()
    app.dependency_overrides[get_model_client] = lambda: model
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def headers(ip: str | None = "203.0.113.7", country: str = "BR", **extra: str) -> dict[str, str]:
    base = {"Origin": ORIGIN, "x-vercel-ip-country": country}
    if ip is not None:
        base["x-vercel-forwarded-for"] = ip
    return base | extra


def analyze(api: TestClient, text: str = JOB, **kwargs: str | None) -> httpx2.Response:
    return api.post("/analyses", json={"text": text, "language": "pt"}, headers=headers(**kwargs))


def new_ip(number: int) -> str:
    return f"198.51.{number // 250}.{number % 250 + 1}"


def test_visitante_faz_dez_analises_e_a_decima_primeira_e_recusada(api: TestClient, model: Model) -> None:
    assert [analyze(api).status_code for _ in range(10)] == [200] * 10

    refused = analyze(api)

    assert refused.status_code == 429
    assert refused.json() == {
        "code": "rate_limited",
        "message": "Você chegou ao limite de 10 análises por hoje. Tente de novo amanhã.",
    }
    assert refused.headers["access-control-allow-origin"] == ORIGIN
    assert model.calls == 10
    assert analyze(api, ip="203.0.113.8").status_code == 200


def test_teto_do_dia_e_disponibilidade(api: TestClient, model: Model) -> None:
    before = api.get("/analyses/availability", headers=headers())
    assert before.json() == {"available": True, "reason": None}

    assert {analyze(api, ip=new_ip(number)).status_code for number in range(150)} == {200}

    after = api.get("/analyses/availability", headers=headers(ip=new_ip(400)))
    assert after.json() == {"available": False, "reason": "daily_limit"}
    refused = analyze(api, ip=new_ip(401))
    assert refused.status_code == 503
    assert refused.json() == {
        "code": "daily_limit_reached",
        "message": "As análises de hoje acabaram. Tente de novo amanhã.",
    }
    assert refused.headers["access-control-allow-origin"] == ORIGIN
    assert model.calls == 150


def test_visitante_recusado_nao_gasta_o_total_do_dia(api: TestClient) -> None:
    for _ in range(40):
        analyze(api)

    # 10 do primeiro visitante e mais 140 de outros: exatamente o teto.
    statuses = [analyze(api, ip=new_ip(number)).status_code for number in range(141)]

    assert statuses == [200] * 140 + [503]


def test_disponibilidade_diz_o_pais_e_nao_gasta_analise(api: TestClient, redis: Redis) -> None:
    blocked = api.get("/analyses/availability", headers=headers(country="DE"))
    for _ in range(12):
        api.get("/analyses/availability", headers=headers())

    assert blocked.json() == {"available": False, "reason": "region"}
    assert redis.total == 0
    assert analyze(api).status_code == 200


def test_pedidos_simultaneos_nao_furam_o_limite(api: TestClient, model: Model) -> None:
    with ThreadPoolExecutor(max_workers=25) as pool:
        statuses = [r.status_code for r in pool.map(lambda _: analyze(api), range(25))]

    assert sorted(statuses) == [200] * 10 + [429] * 15
    assert model.calls == 10


def test_pedido_que_nao_chega_a_ia_nao_conta(api: TestClient, redis: Redis) -> None:
    assert analyze(api, text="curta").status_code == 422
    assert analyze(api, country="DE").status_code == 403
    big = api.post("/analyses", content=b"x" * (MAX_BODY + 1), headers=headers())
    assert big.status_code == 413

    assert redis.total == 0


def test_falha_da_ia_conta(api: TestClient, model: Model) -> None:
    model.fails = True
    assert [analyze(api).status_code for _ in range(10)] == [503] * 10
    model.fails = False

    assert analyze(api).status_code == 429


def test_visitante_por_ip(api: TestClient) -> None:
    def exhaust(**kwargs: str | None) -> None:
        for _ in range(10):
            assert analyze(api, **kwargs).status_code == 200

    # IPv6 do mesmo bloco /64 é o mesmo visitante; de outro bloco, não.
    exhaust(ip="2001:db8:1:1::a")
    assert analyze(api, ip="2001:db8:1:1:ffff::b").status_code == 429
    assert analyze(api, ip="2001:db8:1:2::a").status_code == 200
    # Sem um IP válido no primeiro cabeçalho, vale o `x-real-ip`.
    exhaust(ip=None, **{"x-real-ip": "203.0.113.50"})
    assert analyze(api, ip="nao-e-ip", **{"x-real-ip": "203.0.113.50"}).status_code == 429
    assert analyze(api, ip="203.0.113.50").status_code == 429
    # Sem IP nenhum, o limite é dividido.
    exhaust(ip=None)
    assert analyze(api, ip="tambem-nao-e-ip").status_code == 429


def test_chaves_expiram_depois_do_fim_do_dia_em_los_angeles(api: TestClient, redis: Redis) -> None:
    zone = ZoneInfo("America/Los_Angeles")
    tomorrow = datetime.now(zone).date() + timedelta(days=1)
    midnight = datetime.combine(tomorrow, time(), zone).timestamp()

    analyze(api)

    counted = [key for key, value in redis.values.items() if isinstance(value, int)]
    assert len(counted) >= 2
    for key in counted:
        # Um segundo de folga para o arredondamento; no máximo dois dias de sobra.
        assert midnight - 1 <= redis.expires[key] <= midnight + 172_800


@pytest.mark.parametrize(
    ("before", "after", "renewed"),
    [
        # Em Los Angeles o dia vira às 8h UTC no horário normal e às 7h UTC no de verão.
        ("2027-01-15T07:50:00+00:00", "2027-01-15T08:10:00+00:00", True),
        ("2027-01-14T23:50:00+00:00", "2027-01-15T00:10:00+00:00", False),
        ("2027-07-15T06:50:00+00:00", "2027-07-15T07:10:00+00:00", True),
        ("2027-07-15T05:50:00+00:00", "2027-07-15T06:10:00+00:00", False),
    ],
)
def test_o_limite_renova_a_meia_noite_de_los_angeles(
    api: TestClient, before: str, after: str, renewed: bool
) -> None:
    with time_machine.travel(datetime.fromisoformat(before)):
        assert [analyze(api).status_code for _ in range(11)] == [200] * 10 + [429]
    with time_machine.travel(datetime.fromisoformat(after)):
        assert analyze(api).status_code == (200 if renewed else 429)


@pytest.mark.parametrize("failure", ["rede", "http", "erro200"])
def test_redis_com_problema_nao_derruba_a_analise(
    api: TestClient, redis: Redis, failure: str, caplog: pytest.LogCaptureFixture
) -> None:
    redis.failure = failure
    with caplog.at_level(logging.WARNING):
        assert {analyze(api).status_code for _ in range(12)} == {200}

    assert any(record.levelno >= logging.WARNING for record in caplog.records)
    available = api.get("/analyses/availability", headers=headers())
    assert available.json() == {"available": True, "reason": None}


def test_nada_sensivel_no_redis_nem_no_log(
    api: TestClient, redis: Redis, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG, logger="app"):
        for _ in range(11):
            analyze(api, ip="203.0.113.99")
        redis.failure = "rede"
        analyze(api, ip="203.0.113.99")

    app_log = "\n".join(r.getMessage() for r in caplog.records if r.name.startswith("app"))
    for secret in ("203.0.113.99", SECRET, MARKER):
        assert secret not in "\n".join(redis.sent)
        assert secret not in app_log
    assert TOKEN not in app_log
    assert TOKEN not in "\n".join(redis.sent)


def test_corpo_grande_e_recusado_com_e_sem_content_length(api: TestClient) -> None:
    def pieces() -> Iterator[bytes]:
        for _ in range(3):
            yield b"x" * (MAX_BODY // 2)

    for content in (b"x" * (MAX_BODY + 1), pieces()):
        response = api.post("/analyses", content=content, headers=headers())
        assert response.status_code == 413
        assert response.json() == {
            "code": "body_too_large",
            "message": "O pedido é grande demais. Envie um texto menor.",
        }
        assert response.headers["access-control-allow-origin"] == ORIGIN


def test_corpo_no_limite_passa(api: TestClient) -> None:
    body = json.dumps({"text": JOB, "language": "pt"}).encode()

    response = api.post(
        "/analyses",
        content=body + b" " * (MAX_BODY - len(body)),
        headers=headers(**{"Content-Type": "application/json"}),
    )

    assert response.status_code == 200


@pytest.mark.parametrize("missing", sorted(SECRETS_IN_ENV))
def test_producao_nao_liga_sem_uma_das_variaveis(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, missing: str
) -> None:
    present = {name: value for name, value in SECRETS_IN_ENV.items() if name != missing}
    configure(monkeypatch, tmp_path, **present)

    with pytest.raises(ConfigError, match=re.escape(missing)) as error:
        create_app()

    assert not any(value in str(error.value) for value in present.values())


def test_em_desenvolvimento_a_contagem_pode_ficar_desligada(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, redis: Redis, model: Model
) -> None:
    local = {"ENVIRONMENT": "development", "ALLOW_ANY_COUNTRY": "true"}
    configure(monkeypatch, tmp_path, **local)
    app = create_app()
    app.dependency_overrides[get_model_client] = lambda: model
    with TestClient(app) as client:
        assert {analyze(client).status_code for _ in range(12)} == {200}
    assert redis.sent == []

    configure(monkeypatch, tmp_path, **local, USAGE_HMAC_SECRET=SECRET)
    with pytest.raises(ConfigError, match="UPSTASH_REDIS_REST_URL"):
        create_app()
