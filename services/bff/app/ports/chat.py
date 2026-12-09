from __future__ import annotations

from typing import Any, Protocol


class ChatIndisponivel(Exception):
    """O AbbyChat não aceitou ou não respondeu. A mensagem nunca carrega texto de conversa nem documento."""


class ChatBackend(Protocol):
    """Conversa do assinante no AbbyChat (canal "app")."""

    async def enviar(self, documento: str, nome: str | None, texto: str, client_msg_id: str) -> None: ...

    async def historico(self, documento: str, apos: int, limite: int) -> list[dict[str, Any]]: ...
