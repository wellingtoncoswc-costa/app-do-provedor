from __future__ import annotations

import logging

from app.domain.models import Contato

log = logging.getLogger(__name__)


class DevOtpSender:
    """Só para desenvolvimento local: guarda o último código enviado e registra que houve envio.

    Nunca registra o código em log. O adaptador de produção (AbbyChat/WhatsApp + SMS do SGP)
    entra no Sprint 0, após o spike da API do AbbyChat.
    """

    def __init__(self) -> None:
        self.ultimo: tuple[Contato, str] | None = None

    async def enviar(self, contato: Contato, codigo: str, nome_app: str) -> None:
        self.ultimo = (contato, codigo)
        log.info("OTP de desenvolvimento gerado para %s (%s)", contato.mascarado(), nome_app)
