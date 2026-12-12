"""Chat do app (T6a): REST, sinal interno do AbbyChat e WebSocket. Texto e CPF nunca em log."""

import asyncio
import hashlib
import io
import json
import logging
import time
from collections.abc import Iterator
from typing import Any

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.pubsub.memoria import MemoriaPubsub
from app.adapters.store.memory import MemoryStore
from app.api import chat_routes
from app.config import Settings, TenantConfig
from app.container import Container
from app.main import criar_app
from app.observabilidade import FormatadorJson
from app.ports.chat import ChatIndisponivel
from app.services import auth as auth_mod
from tests.fakes import CPF_ATIVO, FakeErp, FakePush

TENANTS = {"vips-fibra": TenantConfig("vips-fibra", "Vip's", "https://sgp.invalid", "app", "tok")}
H = {"X-Tenant": "vips-fibra"}
ID = "abcdef123456"
SEGREDO_TEXTO = "texto-sigiloso-da-conversa-9f3a"
OUTRO_CPF = "11144477735"


class ChatFalso:
    def __init__(self) -> None:
        self.enviados: list[tuple[str, str | None, str, str]] = []
        self.consultas: list[tuple[str, int, int]] = []
        self.erro: Exception | None = None

    async def enviar(self, documento: str, nome: str | None, texto: str, client_msg_id: str) -> None:
        if self.erro:
            raise self.erro
        self.enviados.append((documento, nome, texto, client_msg_id))

    async def historico(self, documento: str, apos: int, limite: int) -> list[dict[str, Any]]:
        if self.erro:
            raise self.erro
        self.consultas.append((documento, apos, limite))
        return [{"id": apos + 1, "autor": "ia", "texto": "olá", "criada_em": "2026-12-09T12:00:00", "anexos": []}]


@pytest.fixture(autouse=True)
def _sem_limite_de_envios(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)


def _montar(push: Any = None, **cfg: Any) -> tuple[Any, ChatFalso, MemoriaPubsub, DevOtpSender]:
    base: dict[str, Any] = {
        "redis_url": None,
        "sentry_dsn": None,
        "ambiente": "dev",
        "chat_habilitado": True,
        "chat_abbychat_url": "http://abbychat.interno:8000",
        "chat_abbychat_key": "k-chat",
        "chat_callback_key": "k-cb",
    }
    settings = Settings(jwt_secret="x" * 40, **{**base, **cfg})  # type: ignore[arg-type]
    chat, ps, sender = ChatFalso(), MemoriaPubsub(), DevOtpSender()
    container = Container.montar(
        settings,
        TENANTS,
        store=MemoryStore(),
        sender=sender,
        erps={"vips-fibra": FakeErp()},
        chat_backend=chat,
        pubsub=ps,
        push=push,
    )
    return criar_app(container), chat, ps, sender


def _entrar(c: TestClient, sender: DevOtpSender) -> str:
    desafio = c.post("/v1/auth/iniciar", json={"documento": CPF_ATIVO}, headers=H).json()["desafio"]
    c.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0}, headers=H)
    assert sender.ultimo is not None
    r = c.post(
        "/v1/auth/verificar",
        json={"desafio": desafio, "codigo": sender.ultimo[1], "dispositivo": "aparelho-0001"},
        headers=H,
    )
    return str(r.json()["access_token"])


def _auth(token: str) -> dict[str, str]:
    return {**H, "Authorization": f"Bearer {token}"}


@pytest.fixture
def log_acesso() -> Iterator[io.StringIO]:
    saida = io.StringIO()
    h = logging.StreamHandler(saida)
    h.setFormatter(FormatadorJson())
    lg = logging.getLogger("bff.acesso")
    lg.addHandler(h)
    lg.setLevel(logging.INFO)
    yield saida
    lg.removeHandler(h)


# ----------------------------------------------------------------------------- REST
def test_chat_desligado_503_e_sinal_interno_404() -> None:
    app, *_ = _montar(chat_habilitado=False, chat_abbychat_url=None, chat_abbychat_key=None, chat_callback_key=None)
    with TestClient(app) as c:
        # sem container.chat não há como autenticar o chat, mas a rota ainda exige sessão: 401 antes de tudo
        assert c.post("/v1/chat/mensagens", json={"texto": "oi", "client_msg_id": ID}, headers=H).status_code == 401
        assert (
            c.post("/internal/chat/saida", json={"cpfcnpj": CPF_ATIVO}, headers={"X-Chat-Key": "x"}).status_code == 404
        )


def test_chat_desligado_com_sessao_valida_da_503() -> None:
    app, chat, _, sender = _montar(
        chat_habilitado=False, chat_abbychat_url=None, chat_abbychat_key=None, chat_callback_key=None
    )
    with TestClient(app) as c:
        h = _auth(_entrar(c, sender))
        r = c.post("/v1/chat/mensagens", json={"texto": "oi", "client_msg_id": ID}, headers=h)
        assert r.status_code == 503 and r.json()["detail"]["codigo"] == "CHAT_INDISPONIVEL"
        assert c.get("/v1/chat/mensagens", headers=h).status_code == 503
    assert chat.enviados == []


def test_enviar_usa_o_documento_da_sessao_nunca_o_do_corpo() -> None:
    app, chat, _, sender = _montar()
    with TestClient(app) as c:
        h = _auth(_entrar(c, sender))
        r = c.post(
            "/v1/chat/mensagens",
            json={"texto": "oi", "client_msg_id": ID, "cpfcnpj": OUTRO_CPF, "documento": OUTRO_CPF},
            headers=h,
        )
    assert r.status_code == 202
    assert chat.enviados == [(CPF_ATIVO, None, "oi", ID)]


def test_enviar_exige_sessao() -> None:
    app, chat, *_ = _montar()
    with TestClient(app) as c:
        assert c.post("/v1/chat/mensagens", json={"texto": "oi", "client_msg_id": ID}, headers=H).status_code == 401
        assert c.get("/v1/chat/mensagens", headers=H).status_code == 401
    assert chat.enviados == []


@pytest.mark.parametrize(
    "corpo",
    [
        {"texto": "", "client_msg_id": ID},
        {"texto": "x" * 2001, "client_msg_id": ID},
        {"texto": "oi", "client_msg_id": "curto"},
        {"texto": "oi"},
        {"client_msg_id": ID},
    ],
)
def test_enviar_valida_a_entrada(corpo: dict[str, str]) -> None:
    app, chat, _, sender = _montar()
    with TestClient(app) as c:
        r = c.post("/v1/chat/mensagens", json=corpo, headers=_auth(_entrar(c, sender)))
    assert r.status_code == 422 and chat.enviados == []


def test_piloto_so_libera_os_documentos_listados() -> None:
    app, chat, _, sender = _montar(chat_documentos_piloto=OUTRO_CPF)
    with TestClient(app) as c:
        h = _auth(_entrar(c, sender))
        r = c.post("/v1/chat/mensagens", json={"texto": "oi", "client_msg_id": ID}, headers=h)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "CHAT_INDISPONIVEL"
        assert CPF_ATIVO not in r.text and OUTRO_CPF not in r.text
        assert c.get("/v1/chat/mensagens", headers=h).status_code == 403
    assert chat.enviados == []


def test_piloto_com_o_documento_da_sessao_libera_mesmo_com_mascara() -> None:
    app, chat, _, sender = _montar(chat_documentos_piloto=f" 529.982.247-25 , {OUTRO_CPF}")
    with TestClient(app) as c:
        r = c.post("/v1/chat/mensagens", json={"texto": "oi", "client_msg_id": ID}, headers=_auth(_entrar(c, sender)))
    assert r.status_code == 202


def test_limite_de_mensagens_por_documento() -> None:
    app, chat, _, sender = _montar()
    with TestClient(app) as c:
        h = _auth(_entrar(c, sender))
        codigos = [
            c.post("/v1/chat/mensagens", json={"texto": "oi", "client_msg_id": f"id-{i:08d}"}, headers=h).status_code
            for i in range(16)
        ]
        r = c.post("/v1/chat/mensagens", json={"texto": "oi", "client_msg_id": "id-99999999"}, headers=h)
    assert codigos == [202] * 15 + [429]
    assert r.headers["Retry-After"] == "60" and r.json()["detail"]["codigo"] == "LIMITE_DE_MENSAGENS"


def test_falha_do_abbychat_vira_502_sem_vazar_nada() -> None:
    app, chat, _, sender = _montar()
    chat.erro = ChatIndisponivel("AbbyChat respondeu 503")
    with TestClient(app) as c:
        h = _auth(_entrar(c, sender))
        r = c.post("/v1/chat/mensagens", json={"texto": SEGREDO_TEXTO, "client_msg_id": ID}, headers=h)
        r2 = c.get("/v1/chat/mensagens", headers=h)
    assert r.status_code == r2.status_code == 502 and r.json()["detail"]["codigo"] == "CHAT_INDISPONIVEL"
    assert SEGREDO_TEXTO not in r.text and CPF_ATIVO not in r.text


def test_texto_e_cpf_nunca_aparecem_no_log(log_acesso: io.StringIO, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    app, chat, _, sender = _montar()
    with TestClient(app) as c:
        h = _auth(_entrar(c, sender))
        c.post("/v1/chat/mensagens", json={"texto": SEGREDO_TEXTO, "client_msg_id": ID}, headers=h)
        c.get("/v1/chat/mensagens?apos=3", headers=h)
    for saida in (log_acesso.getvalue(), caplog.text):
        assert SEGREDO_TEXTO not in saida and CPF_ATIVO not in saida
    rotas = [json.loads(x)["rota"] for x in log_acesso.getvalue().strip().splitlines()]
    assert "/v1/chat/mensagens" in rotas


def test_historico_consulta_com_o_documento_da_sessao_apos_e_limite() -> None:
    app, chat, _, sender = _montar()
    with TestClient(app) as c:
        h = _auth(_entrar(c, sender))
        r = c.get("/v1/chat/mensagens?apos=5&limite=20", headers=h)
        padrao = c.get("/v1/chat/mensagens", headers=h)
    assert r.status_code == 200 and r.json()[0]["id"] == 6 and r.json()[0]["autor"] == "ia"
    assert padrao.status_code == 200
    assert chat.consultas == [(CPF_ATIVO, 5, 20), (CPF_ATIVO, 0, 50)]


@pytest.mark.parametrize("query", ["apos=-1", "limite=0", "limite=101", "apos=abc"])
def test_historico_valida_os_parametros(query: str) -> None:
    app, chat, _, sender = _montar()
    with TestClient(app) as c:
        r = c.get(f"/v1/chat/mensagens?{query}", headers=_auth(_entrar(c, sender)))
    assert r.status_code == 422 and chat.consultas == []


# ----------------------------------------------------------------------------- sinal interno do AbbyChat
def _canal(tenant: str, doc: str) -> str:
    return f"chat:{tenant}:{hashlib.sha256(doc.encode()).hexdigest()[:32]}"


def test_sinal_interno_exige_a_chave_certa() -> None:
    app, *_ = _montar()
    with TestClient(app) as c:
        for chave in (None, "", "errada", "k-c", "k-cb "):
            h = {} if chave is None else {"X-Chat-Key": chave}
            assert c.post("/internal/chat/saida", json={"cpfcnpj": CPF_ATIVO}, headers=h).status_code == 401


def test_sinal_interno_valida_o_documento_e_publica_so_um_sinal(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    app, _, ps, _ = _montar()
    publicados: list[tuple[str, str]] = []
    original = ps.publicar

    async def espiar(canal: str, mensagem: str) -> int:
        publicados.append((canal, mensagem))
        return await original(canal, mensagem)

    ps.publicar = espiar  # type: ignore[method-assign]
    with TestClient(app) as c:
        h = {"X-Chat-Key": "k-cb"}
        assert c.post("/internal/chat/saida", json={"cpfcnpj": "123"}, headers=h).status_code == 422
        assert c.post("/internal/chat/saida", json={"cpfcnpj": "529.982.247-25"}, headers=h).status_code == 204
    assert publicados == [(_canal("vips-fibra", CPF_ATIVO), "nova")]
    assert CPF_ATIVO not in caplog.text


# ----------------------------------------------------------------------------- WebSocket
def _encerrar(ws: Any, ps: MemoriaPubsub) -> None:
    """Fecha o WebSocket e ESPERA o handler terminar (ele desinscreve do canal no `finally`).

    Sem isso o teste termina antes do handler processar a desconexão e o portal do Starlette o cancela, o que
    aparecia como `CancelledError` em ~10% das execuções (corrida do cliente de teste, não do servidor).
    """
    ws.close()
    limite = time.monotonic() + 3
    while ps._filas and time.monotonic() < limite:  # type: ignore[attr-defined]
        time.sleep(0.01)
    assert not ps._filas, "o handler do WebSocket não terminou depois do fechamento"  # type: ignore[attr-defined]


def _abrir(c: TestClient, token: str, tenant: str = "vips-fibra") -> Any:
    ws = c.websocket_connect(f"/v1/chat/ws?tenant={tenant}")
    return ws


def test_ws_conecta_com_token_no_primeiro_frame_e_recebe_o_sinal_sem_texto() -> None:
    app, _, ps, sender = _montar()
    with TestClient(app) as c:
        token = _entrar(c, sender)
        with _abrir(c, token) as ws:
            ws.send_json({"tipo": "auth", "token": token})
            assert ws.receive_json() == {"tipo": "pronto"}
            assert (
                c.post("/internal/chat/saida", json={"cpfcnpj": CPF_ATIVO}, headers={"X-Chat-Key": "k-cb"}).status_code
                == 204
            )
            assert ws.receive_json() == {"tipo": "nova_mensagem"}
            _encerrar(ws, ps)


def test_ws_sinal_de_outro_assinante_nao_chega() -> None:
    app, _, ps, sender = _montar()
    with TestClient(app) as c:
        token = _entrar(c, sender)
        with _abrir(c, token) as ws:
            ws.send_json({"tipo": "auth", "token": token})
            ws.receive_json()
            c.post("/internal/chat/saida", json={"cpfcnpj": OUTRO_CPF}, headers={"X-Chat-Key": "k-cb"})  # não é o dono
            c.post("/internal/chat/saida", json={"cpfcnpj": CPF_ATIVO}, headers={"X-Chat-Key": "k-cb"})
            assert ws.receive_json() == {"tipo": "nova_mensagem"}  # o PRIMEIRO que chega já é o do dono
            _encerrar(ws, ps)


def test_ws_sem_o_frame_de_auth_no_prazo_fecha_com_4401(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(chat_routes, "AUTH_TIMEOUT_S", 0.3)
    app, *_ = _montar()
    with TestClient(app) as c, _abrir(c, "") as ws, pytest.raises(WebSocketDisconnect) as e:
        ws.receive_json()
    assert e.value.code == 4401


@pytest.mark.parametrize(
    "frame",
    [
        {"tipo": "auth", "token": "isto-nao-e-um-jwt"},
        {"tipo": "auth"},
        {"tipo": "outra-coisa", "token": "x"},
        {"token": "x"},
    ],
)
def test_ws_token_ou_frame_invalido_fecha_com_4401(frame: dict[str, str]) -> None:
    app, *_ = _montar()
    with TestClient(app) as c, _abrir(c, "") as ws:
        ws.send_json(frame)
        with pytest.raises(WebSocketDisconnect) as e:
            ws.receive_json()
    assert e.value.code == 4401


def test_ws_token_de_aparelho_revogado_fecha_com_4401() -> None:
    app, _, _, sender = _montar()
    with TestClient(app) as c:
        token = _entrar(c, sender)
        familia = c.get("/v1/conta/aparelhos", headers=_auth(token)).json()[0]["id"]
        assert c.delete(f"/v1/conta/aparelhos/{familia}", headers=_auth(token)).status_code == 204
        with _abrir(c, token) as ws:
            ws.send_json({"tipo": "auth", "token": token})
            with pytest.raises(WebSocketDisconnect) as e:
                ws.receive_json()
    assert e.value.code == 4401


def test_ws_tenant_desconhecido_ou_token_de_outro_tenant_fecha_com_4401() -> None:
    app, _, _, sender = _montar()
    with TestClient(app) as c:
        token = _entrar(c, sender)
        with _abrir(c, token, tenant="nao-existe") as ws:
            ws.send_json({"tipo": "auth", "token": token})
            with pytest.raises(WebSocketDisconnect) as e:
                ws.receive_json()
    assert e.value.code == 4401


def test_ws_fora_do_piloto_ou_chat_desligado_fecha_com_4403() -> None:
    for cfg in ({"chat_documentos_piloto": OUTRO_CPF},):
        app, _, _, sender = _montar(**cfg)
        with TestClient(app) as c:
            token = _entrar(c, sender)
            with _abrir(c, token) as ws:
                ws.send_json({"tipo": "auth", "token": token})
                with pytest.raises(WebSocketDisconnect) as e:
                    ws.receive_json()
            assert e.value.code == 4403
    app, _, _, sender = _montar(
        chat_habilitado=False, chat_abbychat_url=None, chat_abbychat_key=None, chat_callback_key=None
    )
    with TestClient(app) as c:
        token = _entrar(c, sender)
        with _abrir(c, token) as ws:
            ws.send_json({"tipo": "auth", "token": token})
            with pytest.raises(WebSocketDisconnect) as e:
                ws.receive_json()
        assert e.value.code == 4403


def test_ws_fecha_com_4401_quando_o_token_expira() -> None:
    app, _, _, sender = _montar(access_ttl_segundos=2)
    with TestClient(app) as c:
        token = _entrar(c, sender)
        with _abrir(c, token) as ws:
            ws.send_json({"tipo": "auth", "token": token})
            assert ws.receive_json() == {"tipo": "pronto"}
            with pytest.raises(WebSocketDisconnect) as e:
                ws.receive_json()  # bloqueia até o servidor fechar no vencimento do token
    assert e.value.code == 4401


def test_ws_responde_ping_com_pong() -> None:
    app, _, ps, sender = _montar()
    with TestClient(app) as c:
        token = _entrar(c, sender)
        with _abrir(c, token) as ws:
            ws.send_json({"tipo": "auth", "token": token})
            ws.receive_json()
            ws.send_json({"tipo": "ping"})
            assert ws.receive_json() == {"tipo": "pong"}
            _encerrar(ws, ps)


# ----------------------------------------------------------------------------- configuração
def test_chat_habilitado_exige_url_e_as_duas_chaves() -> None:
    for falta in ("chat_abbychat_url", "chat_abbychat_key", "chat_callback_key"):
        with pytest.raises(RuntimeError, match="(?i)chat"):
            settings = Settings(
                jwt_secret="x" * 40,
                redis_url=None,
                sentry_dsn=None,
                chat_habilitado=True,
                **{
                    "chat_abbychat_url": "http://x",
                    "chat_abbychat_key": "k",
                    "chat_callback_key": "c",
                    falta: None,
                },
            )  # type: ignore[arg-type]
            Container.montar(
                settings, TENANTS, store=MemoryStore(), sender=DevOtpSender(), erps={"vips-fibra": FakeErp()}
            )


# ----------------------------------------------------------------------------- push do chat (T11, RF-054)
TOK = "ExponentPushToken[aaaaaaaaaaaaaaaaaaaaaa]"


def _com_push(c: TestClient, token: str) -> None:
    r = c.put("/v1/push/token", json={"token": TOK, "plataforma": "android"}, headers=_auth(token))
    assert r.status_code == 204


def test_sinal_sem_ouvinte_manda_push_generico_uma_vez_por_janela() -> None:
    push = FakePush()
    app, _, _, sender = _montar(push=push)
    with TestClient(app) as c:
        _com_push(c, _entrar(c, sender))
        h = {"X-Chat-Key": "k-cb"}
        assert c.post("/internal/chat/saida", json={"cpfcnpj": CPF_ATIVO}, headers=h).status_code == 204
        assert c.post("/internal/chat/saida", json={"cpfcnpj": CPF_ATIVO}, headers=h).status_code == 204
    (m,) = push.enviados
    assert m.dados["destino"] == "suporte" and m.corpo == "Você recebeu uma resposta do suporte."


def test_sinal_com_o_chat_aberto_nao_manda_push() -> None:
    push = FakePush()
    app, _, ps, sender = _montar(push=push)
    with TestClient(app) as c:
        _com_push(c, _entrar(c, sender))
        ps._filas[_canal("vips-fibra", CPF_ATIVO)].add(asyncio.Queue())  # type: ignore[attr-defined]
        c.post("/internal/chat/saida", json={"cpfcnpj": CPF_ATIVO}, headers={"X-Chat-Key": "k-cb"})
    assert push.enviados == []


def test_falha_ao_notificar_nao_vira_500_para_o_abbychat() -> None:
    push = FakePush()
    app, _, _, sender = _montar(push=push)
    with TestClient(app) as c:
        _com_push(c, _entrar(c, sender))

        async def quebra(*a: Any, **k: Any) -> Any:
            raise RuntimeError("redis")

        app.state.container.tenants["vips-fibra"].notificacoes.notificar = quebra
        r = c.post("/internal/chat/saida", json={"cpfcnpj": CPF_ATIVO}, headers={"X-Chat-Key": "k-cb"})
    assert r.status_code == 204
