from __future__ import annotations

import asyncio
import smtplib
from email.message import EmailMessage

from app.domain.models import Contato, TipoContato
from app.ports.otp import CanalNaoSuportado, OtpIndisponivel


class SmtpOtpSender:
    """Envia o OTP por e-mail via SMTP + STARTTLS (stdlib). O código só vai no corpo; nunca em log ou exceção."""

    def __init__(self, host: str, porta: int, usuario: str, senha: str, remetente: str) -> None:
        self._host, self._porta, self._usuario, self._senha, self._remetente = host, porta, usuario, senha, remetente

    def _enviar_sync(self, destino: str, codigo: str, nome_app: str) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self._remetente, destino, f"Seu código de acesso — {nome_app}"
        msg.set_content(
            f"Seu código de acesso é {codigo}. Ele vale por 10 minutos. Se não foi você, ignore esta mensagem."
        )
        with smtplib.SMTP(self._host, self._porta, timeout=10) as servidor:
            servidor.starttls()
            servidor.login(self._usuario, self._senha)
            servidor.send_message(msg)

    async def enviar(self, contato: Contato, codigo: str, nome_app: str) -> None:
        if contato.tipo is not TipoContato.EMAIL:
            raise CanalNaoSuportado(contato.tipo.value)
        try:
            await asyncio.to_thread(self._enviar_sync, contato.valor, codigo, nome_app)
        except (OSError, smtplib.SMTPException) as exc:
            # `from None`: a mensagem original do smtplib pode trazer servidor/usuário.
            raise OtpIndisponivel(f"SMTP falhou ({type(exc).__name__})") from None
