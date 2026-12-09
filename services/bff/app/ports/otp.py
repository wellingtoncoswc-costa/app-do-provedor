from __future__ import annotations

from typing import Protocol

from app.domain.models import Contato


class OtpSender(Protocol):
    """Envia o código de login. Produção: AbbyChat (WhatsApp) e SMS do SGP como alternativa."""

    async def enviar(self, contato: Contato, codigo: str, nome_app: str) -> None: ...


class KeyValueStore(Protocol):
    """Armazenamento com expiração (Redis em produção, memória nos testes)."""

    async def get(self, chave: str) -> str | None: ...

    async def set(self, chave: str, valor: str, ttl_segundos: int) -> None: ...

    async def incr(self, chave: str, ttl_segundos: int) -> int: ...

    async def delete(self, chave: str) -> None: ...
