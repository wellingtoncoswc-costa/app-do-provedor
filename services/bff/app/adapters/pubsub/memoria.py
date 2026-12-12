from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager


class MemoriaPubsub:
    """Pub/sub em memória (desenvolvimento e testes). Em produção com mais de um processo, usar o Redis."""

    def __init__(self) -> None:
        self._filas: dict[str, set[asyncio.Queue[str]]] = defaultdict(set)

    async def publicar(self, canal: str, mensagem: str) -> int:
        filas = list(self._filas.get(canal, ()))
        for fila in filas:
            fila.put_nowait(mensagem)
        return len(filas)

    @asynccontextmanager
    async def assinar(self, canal: str) -> AsyncIterator[AsyncIterator[str]]:
        fila: asyncio.Queue[str] = asyncio.Queue()
        self._filas[canal].add(fila)

        async def mensagens() -> AsyncIterator[str]:
            while True:
                yield await fila.get()

        try:
            yield mensagens()
        finally:
            self._filas[canal].discard(fila)
            if not self._filas[canal]:
                self._filas.pop(canal, None)
