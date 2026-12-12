"""Histórico dos testes de velocidade por contrato (T8, RF-034, RN-35). Números informados pelo app: diagnóstico."""

from __future__ import annotations

import json
import time
import uuid
from collections.abc import Callable, Iterable
from dataclasses import asdict

from app.domain.velocidade import TesteVelocidade
from app.ports.otp import KeyValueStore

MAX_ITENS = 200
TTL = 365 * 24 * 3600  # RN-35: 12 meses
MAX_POR_HORA = 10


class LimiteDeTestes(Exception):
    pass


class VelocidadeService:
    def __init__(self, store: KeyValueStore, tenant_id: str, agora: Callable[[], float] = time.time) -> None:
        self._store, self._tenant, self._agora = store, tenant_id, agora

    def _k(self, *partes: str) -> str:
        return ":".join(("vel", self._tenant, *partes))

    async def registrar(
        self,
        contrato_id: int,
        download_mbps: float,
        upload_mbps: float,
        latencia_ms: float,
        jitter_ms: float,
        limitar: bool = True,
    ) -> TesteVelocidade:
        if limitar and await self._store.incr(self._k("limite", str(contrato_id)), 3600) > MAX_POR_HORA:
            raise LimiteDeTestes()
        t = TesteVelocidade(
            uuid.uuid4().hex[:12], int(self._agora()), download_mbps, upload_mbps, latencia_ms, jitter_ms
        )
        await self._store.lpush(self._k("historico", str(contrato_id)), json.dumps(asdict(t)), MAX_ITENS, TTL)
        return t

    async def listar(self, contrato_id: int, limite: int = 30) -> list[TesteVelocidade]:
        brutos = await self._store.lrange(self._k("historico", str(contrato_id)))
        return [TesteVelocidade(**json.loads(b)) for b in brutos[:limite]]

    async def excluir(self, contratos: Iterable[int]) -> None:
        """RN-31: a exclusão de dados do app apaga o histórico de testes de cada contrato do assinante."""
        for c in contratos:
            await self._store.delete(self._k("historico", str(c)))
