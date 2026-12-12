from __future__ import annotations

import time


class MemoryStore:
    """KeyValueStore em memória, para desenvolvimento e testes."""

    def __init__(self) -> None:
        self._dados: dict[str, tuple[str, float]] = {}
        self._conjuntos: dict[str, set[str]] = {}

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

    async def sadd(self, chave: str, membro: str) -> None:
        self._conjuntos.setdefault(chave, set()).add(membro)

    async def smembers(self, chave: str) -> frozenset[str]:
        return frozenset(self._conjuntos.get(chave, ()))

    async def srem(self, chave: str, membro: str) -> None:
        self._conjuntos.get(chave, set()).discard(membro)
