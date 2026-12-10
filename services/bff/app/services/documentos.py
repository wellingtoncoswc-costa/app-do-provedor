"""Documentos do assinante (T10): notas fiscais (RF-020) e documentos do contrato (RF-021).

Nunca registra número da nota, valor, URL nem conteúdo. O ERP é quem sabe de onde baixar; o app só pede por
`contrato` + identificador opaco.
"""

from __future__ import annotations

import hashlib
from datetime import date

from app.domain.documentos import TIPOS_CONTRATO, DocumentoBaixado, NotaFiscal, nota_do_id
from app.ports.erp import ErpPort
from app.ports.otp import KeyValueStore
from app.services.faturas import menos_meses

MESES_NOTAS = 12  # RN-20 ([confirmar período] em docs/02)
MAX_POR_MINUTO = 20
JANELA = 60


class DocumentoNaoEncontrado(Exception):
    """Identificador malformado ou tipo fora da lista fechada: nem chega ao ERP."""


class LimiteDocumentos(Exception):
    """Muitas consultas de documentos do mesmo assinante na janela."""


class DocumentosService:
    def __init__(self, erp: ErpPort, store: KeyValueStore, tenant: str) -> None:
        self._erp = erp
        self._store = store
        self._tenant = tenant

    async def limitar(self, documento: str) -> None:
        chave = f"docs:{self._tenant}:{hashlib.sha256(documento.encode()).hexdigest()[:32]}"
        if await self._store.incr(chave, JANELA) > MAX_POR_MINUTO:
            raise LimiteDocumentos()

    async def notas(self, contrato_id: int, hoje: date | None = None) -> list[NotaFiscal]:
        """Últimos 12 meses, sem canceladas, da mais recente para a mais antiga."""
        limite = menos_meses(hoje or date.today(), MESES_NOTAS)
        todas = await self._erp.listar_notas(contrato_id)
        return sorted(
            (n for n in todas if not n.cancelada and n.emissao >= limite), key=lambda n: n.emissao, reverse=True
        )

    async def nota_pdf(self, contrato_id: int, nota_id: str) -> bytes:
        if nota_do_id(nota_id) is None:
            raise DocumentoNaoEncontrado()
        return await self._erp.baixar_nota(contrato_id, nota_id)

    async def documento(self, contrato_id: int, tipo: str) -> DocumentoBaixado:
        if tipo not in TIPOS_CONTRATO:
            raise DocumentoNaoEncontrado()
        return await self._erp.documento_contrato(contrato_id, tipo)
