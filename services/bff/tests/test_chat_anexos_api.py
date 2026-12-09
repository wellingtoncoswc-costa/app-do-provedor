"""API de mídia do chat: upload (entrada hostil, limites, taxa) e download em stream. Nada sensível em log."""

import io
import json
import logging
from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from starlette.testclient import TestClient

from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.pubsub.memoria import MemoriaPubsub
from app.adapters.store.memory import MemoryStore
from app.config import Settings, TenantConfig
from app.container import Container
from app.main import criar_app
from app.observabilidade import FormatadorJson
from app.ports.chat import AnexoNaoEncontrado, AnexoRecusado, ChatIndisponivel
from app.services import auth as auth_mod
from tests.fakes import CPF_ATIVO, FakeErp

TENANTS = {"vips-fibra": TenantConfig("vips-fibra", "Vip's", "https://sgp.invalid", "app", "tok")}
H = {"X-Tenant": "vips-fibra"}
ID = "abcdef123456"
OUTRO_CPF = "11144477735"
JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"x" * 40
PDF = b"%PDF-1.7\n" + b"x" * 40
M4A = b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00" + b"x" * 40
SEGREDO = "documento-sigiloso-do-assinante-7c1e"


class Baixado:
    def __init__(self, tipo: str, corpo: bytes, tamanho: int | None = None) -> None:
        self.tipo, self.tamanho, self._corpo, self.fechado = (
            tipo,
            len(corpo) if tamanho is None else tamanho,
            corpo,
            False,
        )

    async def iterar(self) -> AsyncIterator[bytes]:
        for i in range(0, len(self._corpo), 8):
            yield self._corpo[i : i + 8]

    async def fechar(self) -> None:
        self.fechado = True


class ChatFalso:
    def __init__(self) -> None:
        self.enviados: list[dict[str, Any]] = []
        self.baixadas: list[tuple[str, int, int]] = []
        self.erro: Exception | None = None
        self.proximo = Baixado("image/jpeg", JPEG)

    async def enviar(self, documento: str, nome: str | None, texto: str, client_msg_id: str) -> None: ...

    async def historico(self, documento: str, apos: int, limite: int) -> list[dict[str, Any]]:
        return []

    async def enviar_anexo(
        self, documento: str, legenda: str | None, client_msg_id: str, nome: str, dados: bytes, mime: str
    ) -> None:
        if self.erro:
            raise self.erro
        self.enviados.append(
            {"doc": documento, "legenda": legenda, "id": client_msg_id, "nome": nome, "dados": dados, "mime": mime}
        )

    async def baixar_anexo(self, documento: str, mensagem_id: int, indice: int) -> Baixado:
        if self.erro:
            raise self.erro
        self.baixadas.append((documento, mensagem_id, indice))
        return self.proximo


@pytest.fixture(autouse=True)
def _sem_limite_de_envios(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)


def _montar(**cfg: Any) -> tuple[Any, ChatFalso, DevOtpSender]:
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
    chat, sender = ChatFalso(), DevOtpSender()
    container = Container.montar(
        settings,
        TENANTS,
        store=MemoryStore(),
        sender=sender,
        erps={"vips-fibra": FakeErp()},
        chat_backend=chat,
        pubsub=MemoriaPubsub(),
    )
    return criar_app(container), chat, sender


def _entrar(c: TestClient, sender: DevOtpSender) -> dict[str, str]:
    desafio = c.post("/v1/auth/iniciar", json={"documento": CPF_ATIVO}, headers=H).json()["desafio"]
    c.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0}, headers=H)
    assert sender.ultimo is not None
    r = c.post(
        "/v1/auth/verificar",
        json={"desafio": desafio, "codigo": sender.ultimo[1], "dispositivo": "aparelho-0001"},
        headers=H,
    )
    return {**H, "Authorization": f"Bearer {r.json()['access_token']}"}


def _enviar(
    c: TestClient, h: dict[str, str], dados: bytes = JPEG, nome: str = "foto.jpg", mime: str = "image/jpeg", **form: str
) -> Any:
    return c.post("/v1/chat/anexos", files={"file": (nome, dados, mime)}, data={"client_msg_id": ID, **form}, headers=h)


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


# ----------------------------------------------------------------------------- upload
@pytest.mark.parametrize(
    "dados,mime,nome",
    [(JPEG, "image/jpeg", "foto.jpg"), (PDF, "application/pdf", "fatura.pdf"), (M4A, "audio/mp4", "voz.m4a")],
)
def test_upload_aceito_usa_o_documento_da_sessao_e_o_mime_detectado(dados: bytes, mime: str, nome: str) -> None:
    app, chat, sender = _montar()
    with TestClient(app) as c:
        h = _entrar(c, sender)
        r = _enviar(c, h, dados, nome, "application/x-mentiroso", legenda="minha legenda", cpfcnpj=OUTRO_CPF)
    assert r.status_code == 202 and r.json() == {"ok": True}
    e = chat.enviados[0]
    assert (e["doc"], e["legenda"], e["id"], e["mime"], e["dados"]) == (
        CPF_ATIVO,
        "minha legenda",
        ID,
        mime,
        dados,
    )  # mime pelos bytes


@pytest.mark.parametrize(
    "hostil",
    [
        b"<html><script>alert(1)</script></html>",
        b"<svg xmlns='http://www.w3.org/2000/svg'/>",
        b"PK\x03\x04" + b"x" * 40,
        b"MZ\x90\x00" + b"x" * 40,
        b"GIF89a" + b"x" * 40,
        b"junk" + PDF,
        b"",
    ],
)
def test_conteudo_hostil_e_recusado_mesmo_com_nome_e_mime_de_imagem(hostil: bytes) -> None:
    app, chat, sender = _montar()
    with TestClient(app) as c:
        r = _enviar(c, _entrar(c, sender), hostil, "foto.jpg", "image/jpeg")
    assert r.status_code == 415 and r.json()["detail"]["codigo"] == "TIPO_NAO_SUPORTADO" and chat.enviados == []


def test_limites_de_tamanho_10mb_e_audio_5mb() -> None:
    app, chat, sender = _montar()
    with TestClient(app) as c:
        h = _entrar(c, sender)
        assert _enviar(c, h, PDF + b"x" * (10 * 1024 * 1024)).status_code == 413
        assert _enviar(c, h, M4A + b"x" * (6 * 1024 * 1024), "v.m4a", "audio/mp4").status_code == 413
        assert _enviar(c, h, PDF + b"x" * (9 * 1024 * 1024), "ok.pdf", "application/pdf").status_code == 202
    assert len(chat.enviados) == 1


@pytest.mark.parametrize("form", [{"client_msg_id": "curto"}, {"legenda": "x" * 501}])
def test_campos_invalidos_422(form: dict[str, str]) -> None:
    app, chat, sender = _montar()
    with TestClient(app) as c:
        h = _entrar(c, sender)
        r = c.post(
            "/v1/chat/anexos",
            files={"file": ("a.jpg", JPEG, "image/jpeg")},
            data={"client_msg_id": ID, **form},
            headers=h,
        )
    assert r.status_code == 422 and chat.enviados == []


def test_sem_arquivo_ou_sem_sessao() -> None:
    app, chat, sender = _montar()
    with TestClient(app) as c:
        h = _entrar(c, sender)
        assert c.post("/v1/chat/anexos", data={"client_msg_id": ID}, headers=h).status_code == 422
        assert (
            c.post(
                "/v1/chat/anexos", files={"file": ("a.jpg", JPEG, "image/jpeg")}, data={"client_msg_id": ID}, headers=H
            ).status_code
            == 401
        )
    assert chat.enviados == []


def test_piloto_desligado_e_limite_de_taxa() -> None:
    app, chat, sender = _montar(chat_documentos_piloto=OUTRO_CPF)
    with TestClient(app) as c:
        h = _entrar(c, sender)
        r = _enviar(c, h)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "CHAT_INDISPONIVEL"
        assert c.get("/v1/chat/anexos/1/0", headers=h).status_code == 403
    app, chat, sender = _montar(
        chat_habilitado=False, chat_abbychat_url=None, chat_abbychat_key=None, chat_callback_key=None
    )
    with TestClient(app) as c:
        h = _entrar(c, sender)
        assert _enviar(c, h).status_code == 503 and c.get("/v1/chat/anexos/1/0", headers=h).status_code == 503
    app, chat, sender = _montar()
    with TestClient(app) as c:
        h = _entrar(c, sender)
        codigos = [
            c.post(
                "/v1/chat/anexos",
                files={"file": ("a.jpg", JPEG, "image/jpeg")},
                data={"client_msg_id": f"id-{i:08d}"},
                headers=h,
            ).status_code
            for i in range(11)
        ]
        r = c.post(
            "/v1/chat/anexos",
            files={"file": ("a.jpg", JPEG, "image/jpeg")},
            data={"client_msg_id": "id-99999999"},
            headers=h,
        )
    assert codigos == [202] * 10 + [429] and r.headers["Retry-After"] == "60"


@pytest.mark.parametrize(
    "erro,status,codigo",
    [
        (AnexoRecusado("TIPO_NAO_SUPORTADO"), 415, "TIPO_NAO_SUPORTADO"),
        (AnexoRecusado("ARQUIVO_GRANDE"), 413, "ARQUIVO_GRANDE"),
        (AnexoRecusado("COTA_DIARIA"), 429, "COTA_DIARIA"),
        (ChatIndisponivel("AbbyChat respondeu 503"), 502, "CHAT_INDISPONIVEL"),
    ],
)
def test_recusas_e_falhas_do_abbychat_viram_erros_da_api_sem_vazar_nada(
    erro: Exception, status: int, codigo: str
) -> None:
    app, chat, sender = _montar()
    chat.erro = erro
    with TestClient(app) as c:
        r = _enviar(c, _entrar(c, sender), JPEG, f"{SEGREDO}.jpg", legenda=SEGREDO)
    assert r.status_code == status and r.json()["detail"]["codigo"] == codigo
    assert SEGREDO not in r.text and CPF_ATIVO not in r.text


def test_nome_legenda_e_cpf_nunca_aparecem_no_log(log_acesso: io.StringIO, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    app, chat, sender = _montar()
    with TestClient(app) as c:
        h = _entrar(c, sender)
        _enviar(c, h, JPEG, f"{SEGREDO}.jpg", legenda=SEGREDO)
        c.get("/v1/chat/anexos/5/0", headers=h)
    for saida in (log_acesso.getvalue(), caplog.text):
        assert SEGREDO not in saida and CPF_ATIVO not in saida
    rotas = {json.loads(x)["rota"] for x in log_acesso.getvalue().strip().splitlines()}
    assert {"/v1/chat/anexos", "/v1/chat/anexos/{mensagem_id}/{indice}"} <= rotas  # template, nunca o id real


# ----------------------------------------------------------------------------- download
def test_download_entrega_os_bytes_com_tipo_da_lista_nosniff_e_cache_privado_e_fecha_o_upstream() -> None:
    app, chat, sender = _montar()
    chat.proximo = Baixado("application/pdf", PDF)
    with TestClient(app) as c:
        r = c.get("/v1/chat/anexos/12/3", headers=_entrar(c, sender))
    assert r.status_code == 200 and r.content == PDF
    assert r.headers["content-type"] == "application/pdf" and r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["cache-control"].startswith("private") and r.headers["content-disposition"] == "inline"
    assert r.headers["content-length"] == str(len(PDF))
    assert chat.baixadas == [(CPF_ATIVO, 12, 3)]  # documento DA SESSÃO
    assert chat.proximo.fechado is True


def test_download_inexistente_ou_de_outro_dono_e_404_uniforme() -> None:
    app, chat, sender = _montar()
    chat.erro = AnexoNaoEncontrado()
    with TestClient(app) as c:
        r = c.get("/v1/chat/anexos/12/0", headers=_entrar(c, sender))
    assert r.status_code == 404 and r.json()["detail"]["codigo"] == "ANEXO_NAO_ENCONTRADO"


def test_download_falha_do_abbychat_502_e_sem_sessao_401() -> None:
    app, chat, sender = _montar()
    with TestClient(app) as c:
        assert c.get("/v1/chat/anexos/1/0", headers=H).status_code == 401
        chat.erro = ChatIndisponivel("x")
        assert c.get("/v1/chat/anexos/1/0", headers=_entrar(c, sender)).status_code == 502


@pytest.mark.parametrize(
    "caminho",
    [
        "/v1/chat/anexos/0/0",
        "/v1/chat/anexos/-1/0",
        "/v1/chat/anexos/1/-1",
        "/v1/chat/anexos/1/51",
        "/v1/chat/anexos/abc/0",
    ],
)
def test_download_valida_os_parametros_422(caminho: str) -> None:
    app, chat, sender = _montar()
    with TestClient(app) as c:
        r = c.get(caminho, headers=_entrar(c, sender))
    assert r.status_code == 422 and chat.baixadas == []
