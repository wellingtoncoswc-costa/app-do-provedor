from email.message import EmailMessage
from unittest.mock import MagicMock, patch

import pytest

from app.adapters.otp.roteador import RoteadorOtpSender
from app.adapters.otp.smtp_sender import SmtpOtpSender
from app.domain.models import Contato, TipoContato
from app.ports.otp import CanalNaoSuportado, OtpIndisponivel


def _sender() -> SmtpOtpSender:
    return SmtpOtpSender("smtp.exemplo", 587, "usuario", "senha-secreta", "Vip's Fibra <nao-responda@exemplo.com>")


async def test_RN01_envia_email_com_codigo_no_corpo_via_starttls() -> None:
    with patch("app.adapters.otp.smtp_sender.smtplib.SMTP") as smtp:
        servidor = smtp.return_value.__enter__.return_value
        await _sender().enviar(Contato(TipoContato.EMAIL, "maria@exemplo.com"), "123456", "Vip's Fibra Cliente")
    smtp.assert_called_once_with("smtp.exemplo", 587, timeout=10)
    servidor.starttls.assert_called_once()
    servidor.login.assert_called_once_with("usuario", "senha-secreta")
    msg: EmailMessage = servidor.send_message.call_args.args[0]
    assert msg["To"] == "maria@exemplo.com" and "123456" in msg.get_content()
    assert "123456" not in msg["Subject"]


async def test_telefone_nao_suportado_no_smtp() -> None:
    with pytest.raises(CanalNaoSuportado):
        await _sender().enviar(Contato(TipoContato.CELULAR, "73999991234"), "123456", "x")


async def test_falha_smtp_vira_otp_indisponivel_sem_vazar_codigo_nem_senha() -> None:
    with (
        patch("app.adapters.otp.smtp_sender.smtplib.SMTP", side_effect=OSError("senha-secreta 654321")),
        pytest.raises(OtpIndisponivel) as e,
    ):
        await _sender().enviar(Contato(TipoContato.EMAIL, "maria@exemplo.com"), "654321", "x")
    assert "654321" not in str(e.value) and "senha-secreta" not in str(e.value)
    assert e.value.__cause__ is None and e.value.__suppress_context__


async def _ok(*_: object) -> None:
    return None


async def test_roteador_escolhe_o_canal_pelo_tipo() -> None:
    zap, mail = MagicMock(), MagicMock()
    zap.enviar, mail.enviar = MagicMock(side_effect=_ok), MagicMock(side_effect=_ok)
    r = RoteadorOtpSender(whatsapp=zap, email=mail)
    await r.enviar(Contato(TipoContato.CELULAR, "73999991234"), "1", "x")
    await r.enviar(Contato(TipoContato.WHATSAPP, "73999991234"), "1", "x")
    await r.enviar(Contato(TipoContato.EMAIL, "a@b.com"), "1", "x")
    assert zap.enviar.call_count == 2 and mail.enviar.call_count == 1


async def test_roteador_sem_canal_configurado_recusa() -> None:
    r = RoteadorOtpSender(whatsapp=None, email=None)
    with pytest.raises(CanalNaoSuportado):
        await r.enviar(Contato(TipoContato.EMAIL, "a@b.com"), "1", "x")
    with pytest.raises(CanalNaoSuportado):
        await r.enviar(Contato(TipoContato.CELULAR, "73999991234"), "1", "x")
