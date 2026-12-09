from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any, Protocol


class ChatIndisponivel(Exception):
    """O AbbyChat não aceitou ou não respondeu. A mensagem nunca carrega texto de conversa nem documento."""


class AnexoNaoEncontrado(Exception):
    """O anexo não existe ou não é deste assinante (o AbbyChat não distingue, de propósito)."""


class AnexoRecusado(Exception):
    """O AbbyChat recusou o arquivo. `codigo`: TIPO_NAO_SUPORTADO, ARQUIVO_GRANDE ou COTA_DIARIA."""

    def __init__(self, codigo: str) -> None:
        super().__init__(codigo)
        self.codigo = codigo


class ArquivoBaixado(Protocol):
    tipo: str
    tamanho: int

    def iterar(self) -> AsyncIterator[bytes]: ...

    async def fechar(self) -> None: ...


class ChatBackend(Protocol):
    """Conversa do assinante no AbbyChat (canal "app")."""

    async def enviar(self, documento: str, nome: str | None, texto: str, client_msg_id: str) -> None: ...

    async def historico(self, documento: str, apos: int, limite: int) -> list[dict[str, Any]]: ...

    async def enviar_anexo(
        self, documento: str, legenda: str | None, client_msg_id: str, nome: str, dados: bytes, mime: str
    ) -> None: ...

    async def baixar_anexo(self, documento: str, mensagem_id: int, indice: int) -> ArquivoBaixado: ...
