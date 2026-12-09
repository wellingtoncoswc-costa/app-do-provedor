from __future__ import annotations

from app.domain.models import Contato, TipoContato
from app.ports.otp import CanalNaoSuportado, OtpSender


class RoteadorOtpSender:
    """Escolhe o canal pelo tipo do contato: telefone → WhatsApp (AbbyChat); e-mail → SMTP."""

    def __init__(self, whatsapp: OtpSender | None, email: OtpSender | None) -> None:
        self._whatsapp, self._email = whatsapp, email

    async def enviar(self, contato: Contato, codigo: str, nome_app: str) -> None:
        canal = self._email if contato.tipo is TipoContato.EMAIL else self._whatsapp
        if canal is None:
            raise CanalNaoSuportado(contato.tipo.value)
        await canal.enviar(contato, codigo, nome_app)
