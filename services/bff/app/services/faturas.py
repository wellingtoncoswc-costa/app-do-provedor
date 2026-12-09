"""Regras de faturas (RN-10, RN-11)."""

from __future__ import annotations

from datetime import date

from app.domain.models import CobrancaPix, Fatura, SituacaoFatura
from app.ports.erp import ErpPort

MESES_HISTORICO = 6


def menos_meses(d: date, meses: int) -> date:
    ano, mes = divmod(d.year * 12 + (d.month - 1) - meses, 12)
    mes += 1
    dias_no_mes = [
        31,
        29 if ano % 4 == 0 and (ano % 100 != 0 or ano % 400 == 0) else 28,
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ][mes - 1]
    return date(ano, mes, min(d.day, dias_no_mes))


class FaturasService:
    def __init__(self, erp: ErpPort) -> None:
        self._erp = erp

    async def abertas(self, contrato_id: int) -> list[Fatura]:
        faturas = await self._erp.listar_faturas(contrato_id)
        return sorted((f for f in faturas if f.situacao is SituacaoFatura.ABERTA), key=lambda f: f.vencimento)

    async def pagas(self, contrato_id: int, hoje: date | None = None) -> list[Fatura]:
        """RN-11: só as pagas nos últimos 6 meses, da mais recente para a mais antiga."""
        limite = menos_meses(hoje or date.today(), MESES_HISTORICO)
        faturas = await self._erp.listar_faturas(contrato_id)
        pagas = [f for f in faturas if f.situacao is SituacaoFatura.PAGA and f.pago_em and f.pago_em >= limite]
        return sorted(pagas, key=lambda f: f.pago_em or f.vencimento, reverse=True)

    async def pix(self, contrato_id: int, fatura_id: int) -> CobrancaPix:
        abertas = await self.abertas(contrato_id)
        if not any(f.id == fatura_id for f in abertas):
            raise FaturaNaoEncontrada()
        return await self._erp.gerar_pix(contrato_id, fatura_id)


class FaturaNaoEncontrada(LookupError):
    pass
