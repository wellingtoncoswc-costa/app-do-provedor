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
    def __init__(
        self,
        store: KeyValueStore,
        tenant_id: str,
        agora: Callable[[], float] = time.time,
        max_por_hora: int = MAX_POR_HORA,
    ) -> None:
        self._store, self._tenant, self._agora, self._max_por_hora = store, tenant_id, agora, max_por_hora

    def _k(self, *partes: str) -> str:
        return ":".join(("vel", self._tenant, *partes))

    async def registrar(
        self,
        contrato_id: int,
        *,
        download_mbps: float,
        upload_mbps: float,
        latencia_ms: float,
        jitter_ms: float,
        comodo: str | None = None,
        sinal_dbm: int | None = None,
        banda_ghz: float | None = None,
    ) -> TesteVelocidade:
        if await self._store.incr(self._k("limite", str(contrato_id)), 3600) > self._max_por_hora:
            raise LimiteDeTestes()
        t = TesteVelocidade(
            uuid.uuid4().hex[:12],
            int(self._agora()),
            download_mbps,
            upload_mbps,
            latencia_ms,
            jitter_ms,
            (comodo or "").strip() or None,
            sinal_dbm,
            banda_ghz,
        )
        await self._store.lpush(self._k("historico", str(contrato_id)), json.dumps(asdict(t)), MAX_ITENS, TTL)
        return t

    async def listar(self, contrato_id: int, limite: int = 30) -> list[TesteVelocidade]:
        """Os mais recentes primeiro, só os dos últimos 12 meses (RN-35); item ilegível é ignorado."""
        corte = self._agora() - TTL
        itens: list[TesteVelocidade] = []
        for bruto in await self._store.lrange(self._k("historico", str(contrato_id))):
            try:
                t = TesteVelocidade(**json.loads(bruto))
            except (TypeError, ValueError):
                continue
            if t.em >= corte:
                itens.append(t)
            if len(itens) == limite:
                break
        return itens

    async def excluir(self, contratos: Iterable[int]) -> None:
        """RN-31: a exclusão de dados do app apaga o histórico de testes de cada contrato do assinante."""
        for c in contratos:
            await self._store.delete(self._k("historico", str(c)))
            await self._store.delete(self._k("limite", str(c)))
