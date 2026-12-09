"""Escolha do canal de OTP pelo ambiente e resposta da API quando o envio falha (RN-01)."""

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.otp.roteador import RoteadorOtpSender
from app.adapters.store.memory import MemoryStore
from app.config import Settings, TenantConfig
from app.container import Container, criar_otp_sender
from app.domain.models import Contato
from app.main import criar_app
from app.ports.otp import CanalNaoSuportado, OtpIndisponivel
from tests.fakes import CPF_ATIVO, FakeErp

SEGREDO = "x" * 40
ZAP = {"abbychat_otp_url": "https://a/b", "abbychat_otp_key": "k"}
MAIL = {"smtp_host": "h", "smtp_user": "u", "smtp_password": "p", "smtp_from": "f@x"}


def _settings(**kw: object) -> Settings:
    return Settings(jwt_secret=SEGREDO, **kw)  # type: ignore[arg-type]


def test_dev_sem_canal_usa_o_sender_de_desenvolvimento() -> None:
    assert isinstance(criar_otp_sender(_settings(ambiente="dev")), DevOtpSender)


@pytest.mark.parametrize("canais", [ZAP, MAIL, {**ZAP, **MAIL}])
def test_qualquer_canal_configurado_monta_o_roteador_mesmo_em_producao(canais: dict[str, str]) -> None:
    assert isinstance(criar_otp_sender(_settings(ambiente="prod", **canais)), RoteadorOtpSender)


def test_producao_sem_nenhum_canal_recusa_subir() -> None:
    with pytest.raises(RuntimeError):
        criar_otp_sender(_settings(ambiente="prod"))


def test_smtp_incompleto_nao_conta_como_configurado() -> None:
    with pytest.raises(RuntimeError):
        criar_otp_sender(_settings(ambiente="prod", smtp_host="h", smtp_user="u"))


class _Falha:
    def __init__(self, erro: Exception) -> None:
        self._erro = erro

    async def enviar(self, contato: Contato, codigo: str, nome_app: str) -> None:
        raise self._erro


async def _enviar(erro: Exception) -> httpx.Response:
    tenants = {"vips-fibra": TenantConfig("vips-fibra", "Vip's", "https://sgp.invalid", "app", "tok")}
    container = Container.montar(
        _settings(), tenants, store=MemoryStore(), sender=_Falha(erro), erps={"vips-fibra": FakeErp()}
    )
    transport = httpx.ASGITransport(app=criar_app(container))
    async with httpx.AsyncClient(transport=transport, base_url="http://bff", headers={"X-Tenant": "vips-fibra"}) as c:
        desafio = (await c.post("/v1/auth/iniciar", json={"documento": CPF_ATIVO})).json()["desafio"]
        return await c.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})


async def test_canal_nao_suportado_vira_422() -> None:
    r = await _enviar(CanalNaoSuportado("email"))
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "CANAL_NAO_SUPORTADO"


async def test_envio_indisponivel_vira_502() -> None:
    r = await _enviar(OtpIndisponivel("AbbyChat respondeu 503"))
    assert r.status_code == 502 and r.json()["detail"]["codigo"] == "OTP_INDISPONIVEL"
