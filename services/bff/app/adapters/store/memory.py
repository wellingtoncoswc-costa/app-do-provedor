from __future__ import annotations

import time


class MemoryStore:
    """KeyValueStore em memória, para desenvolvimento e testes."""

    def __init__(self) -> None:
        self._dados: dict[str, tuple[str, float]] = {}
        self._conjuntos: dict[str, set[str]] = {}
        self._listas: dict[str, list[str]] = {}

    def _vivo(self, chave: str) -> str | None:
        item = self._dados.get(chave)
        if item is None:
            return None
        valor, expira = item
        if expira < time.monotonic():
            self._dados.pop(chave, None)
            return None
        return valor

    async def get(self, chave: str) -> str | None:
        return self._vivo(chave)

    async def set(self, chave: str, valor: str, ttl_segundos: int) -> None:
        self._dados[chave] = (valor, time.monotonic() + ttl_segundos)

    async def incr(self, chave: str, ttl_segundos: int) -> int:
        atual = self._vivo(chave)
        if atual is None:
            await self.set(chave, "1", ttl_segundos)
            return 1
        novo = int(atual) + 1
        self._dados[chave] = (str(novo), self._dados[chave][1])
        return novo

    async def delete(self, chave: str) -> None:
        self._dados.pop(chave, None)
        self._conjuntos.pop(chave, None)
        self._listas.pop(chave, None)

    async def sadd(self, chave: str, membro: str, ttl_segundos: int | None = None) -> None:  # TTL só vale no Redis
        self._conjuntos.setdefault(chave, set()).add(membro)

    async def smembers(self, chave: str) -> frozenset[str]:
        return frozenset(self._conjuntos.get(chave, ()))

    async def srem(self, chave: str, membro: str) -> None:
        self._conjuntos.get(chave, set()).discard(membro)

    async def lpush(self, chave: str, valor: str, limite: int, ttl_segundos: int) -> None:
        self._listas[chave] = [valor, *self._listas.get(chave, [])][:limite]

    async def lrange(self, chave: str) -> list[str]:
        return list(self._listas.get(chave, []))
