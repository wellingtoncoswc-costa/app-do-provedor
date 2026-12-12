from __future__ import annotations

from redis.asyncio import Redis


class RedisStore:
    """KeyValueStore em Redis (produção)."""

    def __init__(self, url: str) -> None:
        self._r: Redis = Redis.from_url(url, decode_responses=True)

    async def get(self, chave: str) -> str | None:
        valor = await self._r.get(chave)
        return None if valor is None else str(valor)

    async def set(self, chave: str, valor: str, ttl_segundos: int) -> None:
        await self._r.set(chave, valor, ex=ttl_segundos)

    async def incr(self, chave: str, ttl_segundos: int) -> int:
        async with self._r.pipeline(transaction=True) as p:
            p.incr(chave)
            p.expire(chave, ttl_segundos, nx=True)
            novo, _ = await p.execute()
        return int(novo)

    async def delete(self, chave: str) -> None:
        await self._r.delete(chave)

    async def sadd(self, chave: str, membro: str, ttl_segundos: int | None = None) -> None:
        async with self._r.pipeline(transaction=True) as p:
            p.sadd(chave, membro)
            if ttl_segundos:
                p.expire(chave, ttl_segundos)
            await p.execute()

    async def smembers(self, chave: str) -> frozenset[str]:
        return frozenset(str(m) for m in await self._r.smembers(chave))

    async def srem(self, chave: str, membro: str) -> None:
        await self._r.srem(chave, membro)

    async def lpush(self, chave: str, valor: str, limite: int, ttl_segundos: int) -> None:
        async with self._r.pipeline(transaction=True) as p:
            p.lpush(chave, valor)
            p.ltrim(chave, 0, limite - 1)
            p.expire(chave, ttl_segundos)
            await p.execute()

    async def lrange(self, chave: str) -> list[str]:
        return [str(v) for v in await self._r.lrange(chave, 0, -1)]
