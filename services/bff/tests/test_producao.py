"""Endurecimento para produção: Redis obrigatório, log estruturado sem dado pessoal, Sentry sem PII, /pronto."""

import io
import json
import logging
from collections.abc import Iterator
from unittest.mock import patch

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.store.memory import MemoryStore
from app.config import Settings, TenantConfig
from app.container import Container
from app.main import criar_app
from app.observabilidade import FormatadorJson, iniciar_sentry, limpar_evento
from tests.fakes import CPF_ATIVO, FakeErp

SEGREDO = "x" * 40
TENANTS = {"vips-fibra": TenantConfig("vips-fibra", "Vip's", "https://sgp.invalid", "app", "tok")}


def _settings(**kw: object) -> Settings:
    # redis_url/sentry_dsn explícitos: o Settings lê o .env da pasta e o teste precisa ser hermético
    padrao: dict[str, object] = {"redis_url": None, "sentry_dsn": None, "ambiente": "dev"}
    return Settings(jwt_secret=SEGREDO, **{**padrao, **kw})  # type: ignore[arg-type]


def test_producao_exige_redis() -> None:
    with pytest.raises(RuntimeError, match="Redis"):
        Container.montar(_settings(ambiente="prod"), TENANTS, sender=DevOtpSender(), erps={"vips-fibra": FakeErp()})


def test_dev_sem_redis_usa_memoria() -> None:
    c = Container.montar(_settings(), TENANTS, sender=DevOtpSender(), erps={"vips-fibra": FakeErp()})
    assert isinstance(c.store, MemoryStore)


def _cliente(store: object | None = None) -> httpx.AsyncClient:
    container = Container.montar(
        _settings(),
        TENANTS,
        store=store or MemoryStore(),
        sender=DevOtpSender(),
        erps={"vips-fibra": FakeErp()},  # type: ignore[arg-type]
    )
    transport = httpx.ASGITransport(app=criar_app(container))
    return httpx.AsyncClient(transport=transport, base_url="http://bff", headers={"X-Tenant": "vips-fibra"})


@pytest.fixture
def log_acesso() -> Iterator[io.StringIO]:
    saida = io.StringIO()
    h = logging.StreamHandler(saida)
    h.setFormatter(FormatadorJson())
    logger = logging.getLogger("bff.acesso")
    logger.addHandler(h)
    logger.setLevel(logging.INFO)
    yield saida
    logger.removeHandler(h)


async def test_log_de_acesso_e_json_com_rota_e_sem_dado_pessoal(log_acesso: io.StringIO) -> None:
    async with _cliente() as c:
        await c.post("/v1/auth/iniciar?x=segredo-na-query", json={"documento": CPF_ATIVO})
    linha = json.loads(log_acesso.getvalue().strip().splitlines()[-1])
    assert {"ts", "nivel", "evento", "metodo", "rota", "status", "ms", "request_id"} <= set(linha)
    assert (linha["metodo"], linha["rota"], linha["status"]) == ("POST", "/v1/auth/iniciar", 200)
    bruto = log_acesso.getvalue()
    assert CPF_ATIVO not in bruto and "segredo-na-query" not in bruto and "127.0.0.1" not in bruto


async def test_log_usa_o_template_da_rota_e_nao_o_caminho_real(log_acesso: io.StringIO) -> None:
    async with _cliente() as c:
        await c.delete("/v1/conta/aparelhos/sessao-secreta-123")
        await c.get("/nao-existe/abc")
    linhas = [json.loads(x) for x in log_acesso.getvalue().strip().splitlines()]
    assert linhas[0]["rota"] == "/v1/conta/aparelhos/{aparelho_id}"
    assert linhas[1]["rota"] == "desconhecida"
    assert "sessao-secreta-123" not in log_acesso.getvalue() and "/nao-existe" not in log_acesso.getvalue()


async def test_request_id_e_devolvido_e_aceita_o_do_proxy() -> None:
    async with _cliente() as c:
        gerado = (await c.get("/saude")).headers["X-Request-ID"]
        do_proxy = (await c.get("/saude", headers={"X-Request-ID": "abc12345-req"})).headers["X-Request-ID"]
        invalido = (await c.get("/saude", headers={"X-Request-ID": "x y\n<script>"})).headers["X-Request-ID"]
    assert len(gerado) == 32 and do_proxy == "abc12345-req" and invalido != "x y\n<script>"


def test_excecao_no_log_traz_so_tipo_e_local_nunca_a_mensagem() -> None:
    try:
        raise KeyError("cpf 52998224725 codigo 123456")
    except KeyError:
        registro = logging.LogRecord("x", logging.ERROR, __file__, 1, "falhou", None, __import__("sys").exc_info())
    texto = FormatadorJson().format(registro)
    assert "52998224725" not in texto and "123456" not in texto
    assert json.loads(texto)["erro"].startswith("KeyError @ test_producao.py:")


async def test_pronto_ok_com_redis_vivo() -> None:
    async with _cliente() as c:
        assert (await c.get("/pronto")).status_code == 200


class _StoreQuebrado(MemoryStore):
    async def get(self, chave: str) -> str | None:
        raise ConnectionError("redis://senha@host:6379 fora")


async def test_pronto_503_sem_vazar_detalhe_quando_o_redis_cai() -> None:
    async with _cliente(_StoreQuebrado()) as c:
        r = await c.get("/pronto")
    assert r.status_code == 503 and r.json() == {"status": "indisponivel"} and "senha" not in r.text


def test_sentry_desligado_sem_dsn() -> None:
    with patch("app.observabilidade.sentry_sdk.init") as init:
        assert iniciar_sentry(_settings()) is False
    init.assert_not_called()


def test_sentry_ligado_coleta_o_minimo_possivel() -> None:
    with patch("app.observabilidade.sentry_sdk.init") as init:
        assert iniciar_sentry(_settings(ambiente="prod", sentry_dsn="https://k@o.ingest.sentry.io/1")) is True
    kw = init.call_args.kwargs
    dc = kw["data_collection"]
    assert dc["user_info"] is False and dc["http_bodies"] == [] and dc["stack_frame_variables"] is False
    assert dc["cookies"] == dc["url_query_params"] == {"mode": "off"}
    assert dc["http_headers"] == {"request": {"mode": "off"}}
    assert kw["environment"] == "prod" and kw["before_send"] is limpar_evento and not kw.get("traces_sample_rate")


def test_limpar_evento_remove_o_que_pode_ser_pessoal() -> None:
    evento = {
        "request": {
            "data": {"documento": "52998224725", "codigo": "123456"},
            "headers": {"Authorization": "Bearer x", "X-App-Key": "k"},
            "cookies": {"a": "b"},
            "query_string": "x=1",
            "url": "https://h/v1/auth/iniciar?x=1",
            "method": "POST",
        },
        "user": {"ip_address": "1.2.3.4"},
        "exception": {
            "values": [
                {
                    "type": "KeyError",
                    "value": "cpf 52998224725",
                    "stacktrace": {"frames": [{"vars": {"codigo": "1"}, "lineno": 3}]},
                }
            ]
        },
    }
    limpo = limpar_evento(evento, {})
    assert limpo is not None
    texto = json.dumps(limpo)
    for proibido in ("52998224725", "123456", "Bearer", "X-App-Key", "1.2.3.4", "x=1", '"vars"'):
        assert proibido not in texto
    assert limpo["request"]["method"] == "POST" and limpo["exception"]["values"][0]["type"] == "KeyError"


@pytest.mark.parametrize("caminho", ["/docs", "/redoc", "/openapi.json"])
async def test_documentacao_da_api_fica_fechada_fora_de_dev(caminho: str) -> None:
    c = Container.montar(
        _settings(ambiente="prod", redis_url="redis://x"),
        TENANTS,
        store=MemoryStore(),
        sender=DevOtpSender(),
        erps={"vips-fibra": FakeErp()},
    )
    transport = httpx.ASGITransport(app=criar_app(c))
    async with httpx.AsyncClient(transport=transport, base_url="http://bff") as cl:
        assert (await cl.get(caminho)).status_code == 404


async def test_documentacao_da_api_aberta_em_dev() -> None:
    async with _cliente() as c:
        assert (await c.get("/openapi.json")).status_code == 200


@pytest.mark.parametrize("caminho", ["/saude", "/pronto"])
async def test_monitores_de_disponibilidade_por_HEAD_recebem_200_sem_corpo(caminho: str) -> None:
    async with _cliente() as c:
        r = await c.head(caminho)
    assert r.status_code == 200 and r.content == b""


async def test_HEAD_no_pronto_tambem_da_503_quando_o_redis_cai() -> None:
    async with _cliente(_StoreQuebrado()) as c:
        assert (await c.head("/pronto")).status_code == 503


async def test_HEAD_aparece_no_log_de_acesso_com_a_rota(log_acesso: io.StringIO) -> None:
    async with _cliente() as c:
        await c.head("/saude")
    linha = json.loads(log_acesso.getvalue().strip().splitlines()[-1])
    assert (linha["metodo"], linha["rota"], linha["status"]) == ("HEAD", "/saude", 200)
