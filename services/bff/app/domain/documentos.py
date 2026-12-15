"""Documentos do assinante (T10): notas fiscais e documentos do contrato (RF-020, RF-021)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

Formato = Literal["pdf", "texto"]

# Lista fechada (RN-21). Cancelamento, fidelidade, privacidade e aceite web nunca são expostos.
TIPOS_CONTRATO: dict[str, str] = {
    "contrato": "Contrato de prestação de serviço",
    "termoadesao": "Termo de adesão",
    "termocomodato": "Termo de comodato",
}
# termoadesao: o SGP da Vips devolve PDF (conferido em 2026-12-15); antes vinha HTML e o catálogo dizia "texto", o que
# fazia o app ler os bytes do PDF como texto. Um tipo declarado "texto" ainda converte HTML se o SGP mandar HTML.
FORMATOS: dict[str, Formato] = {"contrato": "pdf", "termoadesao": "pdf", "termocomodato": "pdf"}

_ID_NOTA = re.compile(r"([A-Za-z0-9]{1,5})-([0-9]{1,12})")


@dataclass(frozen=True)
class NotaFiscal:
    id: str
    numero: int
    serie: str
    emissao: date
    valor: Decimal
    cancelada: bool


@dataclass(frozen=True)
class DocumentoBaixado:
    conteudo: bytes
    formato: Formato


def id_da_nota(serie: str, numero: int) -> str:
    return f"{serie}-{numero}"


def nota_do_id(valor: str) -> tuple[str, int] | None:
    """Identificador opaco que o app devolve; qualquer outra forma é recusada."""
    m = _ID_NOTA.fullmatch(valor)
    return (m.group(1), int(m.group(2))) if m else None
