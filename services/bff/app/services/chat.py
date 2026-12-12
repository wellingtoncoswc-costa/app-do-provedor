"""Chat do app (T6a): piloto por CPF, limite de mensagens e sinais em tempo real. Nunca registra texto nem CPF."""

from __future__ import annotations

import hashlib
import re
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager
from typing import Any

from app.ports.chat import ArquivoBaixado, ChatBackend
from app.ports.otp import KeyValueStore
from app.ports.pubsub import Pubsub

MAX_MENSAGENS = 15
MAX_ANEXOS = 10  # por minuto e por documento (o AbbyChat ainda aplica a cota diária)
JANELA_MENSAGENS = 60


class ChatForaDoPiloto(Exception):
    """O documento não está na lista de CPFs piloto."""


class LimiteMensagens(Exception):
    """Muitas mensagens do mesmo documento na janela."""


def normalizar_documento(valor: str) -> str | None:
    doc = re.sub(r"\D", "", valor or "")
    return doc if len(doc) in (11, 14) else None


def parse_piloto(texto: str | None) -> frozenset[str]:
    docs = (normalizar_documento(p) for p in (texto or "").split(","))
    return frozenset(d for d in docs if d)


def canal(tenant: str, documento: str) -> str:
    """Canal do sinal. Só o hash do documento vai para o Redis."""
    return f"chat:{tenant}:{hashlib.sha256(documento.encode()).hexdigest()[:32]}"


class ChatService:
    def __init__(self, backend: ChatBackend, store: KeyValueStore, pubsub: Pubsub, piloto: frozenset[str]) -> None:
        self._backend, self._store, self._pubsub, self._piloto = backend, store, pubsub, piloto

    def liberado(self, documento: str) -> bool:
        """Lista de piloto vazia = todos; preenchida = só os listados."""
        return not self._piloto or documento in self._piloto

    def _exigir(self, documento: str) -> None:
        if not self.liberado(documento):
            raise ChatForaDoPiloto()

    async def enviar(self, tenant: str, documento: str, texto: str, client_msg_id: str) -> None:
        self._exigir(documento)
        chave = f"chat:msg:{tenant}:{hashlib.sha256(documento.encode()).hexdigest()[:32]}"
        if await self._store.incr(chave, JANELA_MENSAGENS) > MAX_MENSAGENS:
            raise LimiteMensagens()
        await self._backend.enviar(documento, None, texto, client_msg_id)

    async def historico(self, documento: str, apos: int, limite: int) -> list[dict[str, Any]]:
        self._exigir(documento)
        return await self._backend.historico(documento, apos, limite)

    async def anexar(
        self, tenant: str, documento: str, legenda: str | None, client_msg_id: str, nome: str, dados: bytes, mime: str
    ) -> None:
        self._exigir(documento)
        chave = f"chat:anx:{tenant}:{hashlib.sha256(documento.encode()).hexdigest()[:32]}"
        if await self._store.incr(chave, JANELA_MENSAGENS) > MAX_ANEXOS:
            raise LimiteMensagens()
        await self._backend.enviar_anexo(documento, legenda, client_msg_id, nome, dados, mime)

    async def baixar_anexo(self, documento: str, mensagem_id: int, indice: int) -> ArquivoBaixado:
        self._exigir(documento)
        return await self._backend.baixar_anexo(documento, mensagem_id, indice)

    async def sinalizar(self, tenant: str, documento: str) -> int:
        """Publica o sinal e devolve quantas conexões abertas do app o receberam."""
        return await self._pubsub.publicar(canal(tenant, documento), "nova")

    def assinar(self, tenant: str, documento: str) -> AbstractAsyncContextManager[AsyncIterator[str]]:
        return self._pubsub.assinar(canal(tenant, documento))
