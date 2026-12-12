from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from redis.asyncio import Redis


class RedisPubsub:
    """Pub/sub em Redis: o sinal publicado por um processo chega às conexões WebSocket de qualquer processo."""

    def __init__(self, url: str) -> None:
        self._r: Redis = Redis.from_url(url, decode_responses=True)

    async def publicar(self, canal: str, mensagem: str) -> int:
        return int(await self._r.publish(canal, mensagem))

    @asynccontextmanager
    async def assinar(self, canal: str) -> AsyncIterator[AsyncIterator[str]]:
        ps = self._r.pubsub()
        await ps.subscribe(canal)

        async def mensagens() -> AsyncIterator[str]:
            async for m in ps.listen():
                if m.get("type") == "message":
                    yield str(m["data"])

        try:
            yield mensagens()
        finally:
            await ps.unsubscribe(canal)
            await ps.aclose()
