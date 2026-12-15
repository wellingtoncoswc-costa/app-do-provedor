"""Lembretes de fatura (T11, RF-060 e RF-061): fatura gerada, vence em 3 dias e vence hoje.

Rodado pelo cron do servidor às 9h e às 15h (Brasília); a segunda execução reenvia o que o Expo recusou na primeira:
    docker exec abby-assinante-prod-bff-1 /app/.venv/bin/python -m app.jobs.lembretes
Só percorre documentos com aparelho de push ativo, com pausa entre eles (o SGP de produção não tem limite conhecido).
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

from dotenv import dotenv_values

from app.config import Settings, carregar_tenants
from app.container import Container, TenantServices
from app.domain.models import Fatura, SituacaoFatura
from app.observabilidade import configurar_logs

log = logging.getLogger("bff.lembretes")

QUARENTA_DIAS = 40 * 24 * 3600
DEZ_ANOS = 10 * 365 * 24 * 3600


def _dia(d: date) -> str:
    return d.strftime("%d/%m")


async def _doc(t: TenantServices, doc: str, hoje: date) -> None:
    cliente = await t.erp.buscar_cliente(doc)
    if cliente is None:
        return
    abertas: list[Fatura] = []
    for contrato in (c for c in cliente.contratos if c.acessivel):
        abertas += [f for f in await t.erp.listar_faturas(contrato.id) if f.situacao is SituacaoFatura.ABERTA]
    n = t.notificacoes
    base = not await n.ja_marcado(doc, "base")  # 1ª varredura: só marca, não avisa o que já existia
    for f in abertas:
        if await n.primeira_vez(doc, f"gerada:{f.id}", QUARENTA_DIAS) and not base:
            await n.notificar(
                doc, "financeiro", "Nova fatura disponível", f"Sua fatura vence em {_dia(f.vencimento)}.", "fatura"
            )
        dias = (f.vencimento - hoje).days
        if dias == 3 and await n.primeira_vez(doc, f"d-3:{f.id}", QUARENTA_DIAS):
            await n.notificar(
                doc,
                "financeiro",
                "Fatura vence em 3 dias",
                f"Vencimento em {_dia(f.vencimento)}. Pague pelo app.",
                "fatura",
            )
        if dias == 0 and await n.primeira_vez(doc, f"d0:{f.id}", QUARENTA_DIAS):
            await n.notificar(doc, "financeiro", "Sua fatura vence hoje", "Pague pelo app e evite atraso.", "fatura")
    for contrato in (c for c in cliente.contratos if c.acessivel):
        for o in await t.erp.listar_ordens_agendadas(contrato.id):
            if o.agendada_para < hoje:
                continue
            # a data entra na marca: reagendar avisa de novo
            if await n.primeira_vez(doc, f"os:{o.id}:{o.agendada_para}", QUARENTA_DIAS) and not base:
                quando = _dia(o.agendada_para) + (f" às {o.hora}" if o.hora else "")
                corpo = f"Sua visita está marcada para {quando}."
                await n.notificar(doc, "avisos_gerais", "Visita técnica agendada", corpo, "notificacoes")
    if base:
        await n.primeira_vez(doc, "base", DEZ_ANOS)  # só depois de marcar todas: falha no meio repete a base


async def varrer(c: Container, hoje: date, pausa: float = 0.2) -> dict[str, int]:
    """Uma varredura. Falha num documento é registrada e não interrompe os outros. Falha do SGP antes de qualquer
    marca deixa o documento intacto; push que falha depois da marca não é reenviado (limitação conhecida)."""
    total = {"documentos": 0, "erros": 0, "reenviados": 0}
    for tid, t in c.tenants.items():
        # push que o Expo recusou numa execução anterior
        total["reenviados"] += await t.notificacoes.reenviar_pendentes()
        for doc in await t.notificacoes.documentos_com_push():
            if not await t.notificacoes.tem_push(doc):
                continue
            total["documentos"] += 1
            try:
                await _doc(t, doc, hoje)
            except Exception:  # noqa: BLE001 - o job segue; a próxima execução tenta de novo
                total["erros"] += 1
                log.exception("Falha ao processar lembretes de um documento (tenant=%s)", tid)
            await asyncio.sleep(pausa)
    return total


async def main() -> int:
    settings = Settings()
    configurar_logs(settings.log_nivel)
    env = {**{k: v for k, v in dotenv_values(".env").items() if v}, **os.environ}
    c = Container.montar(settings, carregar_tenants(settings.tenants_file, env))
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    assert c.store is not None
    if await c.store.incr(f"notif:lembretes:lock:{hoje.isoformat()}", 3600) > 1:
        log.warning("Lembretes já em execução ou executados na última hora; nada a fazer")
        return 0
    r = await varrer(c, hoje)
    log.info("Lembretes concluídos: documentos=%d erros=%d reenviados=%d", r["documentos"], r["erros"], r["reenviados"])
    return 1 if r["erros"] else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
