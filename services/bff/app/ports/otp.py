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

    async def sadd(self, chave: str, membro: str, ttl_segundos: int | None = None) -> None: ...

    async def smembers(self, chave: str) -> frozenset[str]: ...

    async def srem(self, chave: str, membro: str) -> None: ...

    async def lpush(self, chave: str, valor: str, limite: int, ttl_segundos: int) -> None:
        """Põe no começo da lista, mantém só os `limite` mais recentes e renova a validade (atômico no Redis)."""
        ...

    async def lrange(self, chave: str) -> list[str]:
        """A lista inteira, do mais recente para o mais antigo."""
        ...


class CanalNaoSuportado(Exception):
    """O canal do contato não tem envio de OTP configurado (ex.: e-mail sem SMTP)."""


class OtpIndisponivel(Exception):
    """Falha ao entregar o código (serviço de envio fora do ar ou recusou)."""
