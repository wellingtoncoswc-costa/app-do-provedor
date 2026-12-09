import json

import httpx
import pytest
import respx

from app.adapters.otp.abbychat_sender import AbbyChatOtpSender
from app.domain.models import Contato, TipoContato
from app.ports.otp import CanalNaoSuportado, OtpIndisponivel

URL = "https://abbychat.exemplo/internal/app-otp/send"


@pytest.fixture
def sender() -> AbbyChatOtpSender:
    return AbbyChatOtpSender(URL, "chave-secreta", httpx.AsyncClient())


@respx.mock
async def test_RN01_envia_telefone_com_55_e_chave_no_header(sender: AbbyChatOtpSender) -> None:
    rota = respx.post(URL).mock(return_value=httpx.Response(200, json={"ok": True}))
    await sender.enviar(Contato(TipoContato.CELULAR, "(73) 99999-1234"), "123456", "Vip's")
    req = rota.calls[0].request
    assert req.headers["X-App-Key"] == "chave-secreta"
    assert json.loads(req.content) == {"to": "5573999991234", "code": "123456"}


@respx.mock
async def test_numero_ja_com_55_nao_duplica(sender: AbbyChatOtpSender) -> None:
    rota = respx.post(URL).mock(return_value=httpx.Response(200, json={"ok": True}))
    await sender.enviar(Contato(TipoContato.WHATSAPP, "+55 73 99999-1234"), "123456", "x")
    assert json.loads(rota.calls[0].request.content)["to"] == "5573999991234"


async def test_email_nao_suportado(sender: AbbyChatOtpSender) -> None:
    with pytest.raises(CanalNaoSuportado):
        await sender.enviar(Contato(TipoContato.EMAIL, "a@b.com"), "123456", "x")


@respx.mock
@pytest.mark.parametrize("status", [401, 404, 422, 502, 503])
async def test_erro_do_abbychat_vira_otp_indisponivel_sem_vazar_codigo(sender: AbbyChatOtpSender, status: int) -> None:
    respx.post(URL).mock(return_value=httpx.Response(status, json={"detail": "x"}))
    with pytest.raises(OtpIndisponivel) as e:
        await sender.enviar(Contato(TipoContato.CELULAR, "73999991234"), "654321", "x")
    assert "654321" not in str(e.value)


@respx.mock
async def test_rede_fora_vira_otp_indisponivel(sender: AbbyChatOtpSender) -> None:
    respx.post(URL).mock(side_effect=httpx.ConnectError("x"))
    with pytest.raises(OtpIndisponivel) as e:
        await sender.enviar(Contato(TipoContato.CELULAR, "73999991234"), "654321", "x")
    assert "654321" not in str(e.value)
