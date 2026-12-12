from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from typing import Protocol


class Pubsub(Protocol):
    """Sinais entre processos do BFF (Redis em produção, memória nos testes). Só sinais: nunca texto de conversa."""

    async def publicar(self, canal: str, mensagem: str) -> int:
        """Publica o sinal e devolve quantos ouvintes o receberam."""
        ...

    def assinar(self, canal: str) -> AbstractAsyncContextManager[AsyncIterator[str]]: ...
