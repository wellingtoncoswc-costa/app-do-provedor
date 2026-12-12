from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class MensagemPush:
    token: str
    titulo: str
    corpo: str
    dados: dict[str, str]


class PushIndisponivel(Exception):
    """O serviço de push (Expo) está fora do ar ou recusou o lote.

    `invalidos`: tokens que lotes anteriores já tinham devolvido como não registrados (para não se perderem).
    """

    def __init__(self, invalidos: list[str] | None = None) -> None:
        super().__init__()
        self.invalidos = invalidos or []


class PushPort(Protocol):
    async def enviar(self, mensagens: Sequence[MensagemPush]) -> list[str]:
        """Envia as mensagens. Devolve os tokens que o serviço disse não estarem mais registrados."""
        ...
