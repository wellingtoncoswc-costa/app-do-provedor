"""Porta do ERP. O adaptador da v1 é o SGP (TSMX); outros ERPs entram como novos adaptadores."""

from __future__ import annotations

from typing import Protocol

from app.domain.models import Cliente, CobrancaPix, Fatura, StatusConexao


class ErpIndisponivel(RuntimeError):
    """O ERP não respondeu ou respondeu algo inesperado."""


class ErpPort(Protocol):
    async def buscar_cliente(self, documento: str) -> Cliente | None: ...

    async def listar_faturas(self, contrato_id: int) -> list[Fatura]: ...

    async def gerar_pix(self, contrato_id: int, fatura_id: int) -> CobrancaPix: ...

    async def status_conexao(self, contrato_id: int) -> StatusConexao: ...
