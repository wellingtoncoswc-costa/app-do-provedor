"""Porta do ERP. O adaptador da v1 é o SGP (TSMX); outros ERPs entram como novos adaptadores."""

from __future__ import annotations

from datetime import date
from typing import Protocol

from app.domain.documentos import DocumentoBaixado, NotaFiscal
from app.domain.models import Cliente, CobrancaPix, Fatura, OrdemServico, StatusConexao


class ErpIndisponivel(RuntimeError):
    """O ERP não respondeu ou respondeu algo inesperado."""


class DocumentoIndisponivel(RuntimeError):
    """O documento não existe, não está cadastrado ou veio fora da regra (nunca carrega URL nem número)."""


class ErpPort(Protocol):
    async def buscar_cliente(self, documento: str) -> Cliente | None: ...

    async def listar_faturas(self, contrato_id: int) -> list[Fatura]: ...

    async def gerar_pix(self, contrato_id: int, fatura_id: int) -> CobrancaPix: ...

    async def status_conexao(self, contrato_id: int) -> StatusConexao: ...

    async def listar_ordens_agendadas(self, contrato_id: int, a_partir_de: date) -> list[OrdemServico]: ...
    async def listar_notas(self, contrato_id: int) -> list[NotaFiscal]: ...

    async def baixar_nota(self, contrato_id: int, nota_id: str) -> bytes: ...

    async def documento_contrato(self, contrato_id: int, tipo: str) -> DocumentoBaixado: ...
