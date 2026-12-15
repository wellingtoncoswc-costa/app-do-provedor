"""Aviso de visita técnica agendada ou reagendada (T11, ordem de serviço do SGP).

O SGP não tem webhook, então o cron do servidor roda a cada 5 minutos (a notificação sai no mesmo ciclo, que é o mais
perto de "na hora" que o polling permite):
    docker exec abby-assinante-prod-bff-1 /app/.venv/bin/python -m app.jobs.visitas
Só percorre documentos com aparelho de push ativo e só lê OS abertas ou pendentes com visita de hoje em diante.
# ponytail: 1 consulta de cliente + 2 de OS por contrato a cada ciclo; com centenas de assinantes com push, trocar
# por uma consulta global de OS + índice contrato→CPF.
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
from app.observabilidade import configurar_logs

log = logging.getLogger("bff.visitas")

QUARENTA_DIAS = 40 * 24 * 3600
DEZ_ANOS = 10 * 365 * 24 * 3600


async def _doc(t: TenantServices, doc: str, hoje: date) -> None:
    cliente = await t.erp.buscar_cliente(doc)
    if cliente is None:
        return
    n = t.notificacoes
    base = not await n.ja_marcado(doc, "os-base")  # 1ª varredura: só marca, não avisa o que já estava agendado
    for contrato in (c for c in cliente.contratos if c.acessivel):
        for o in await t.erp.listar_ordens_agendadas(contrato.id, hoje):
            # a data entra na marca: reagendar avisa de novo
            if await n.primeira_vez(doc, f"os:{o.id}:{o.agendada_para}", QUARENTA_DIAS) and not base:
                corpo = f"Sua visita está marcada para {o.agendada_para:%d/%m}."
                await n.notificar(doc, "avisos_gerais", "Visita técnica agendada", corpo, "notificacoes")
    if base:
        await n.primeira_vez(doc, "os-base", DEZ_ANOS)  # só depois de marcar tudo: falha no meio repete a base


async def varrer(c: Container, hoje: date, pausa: float = 0.2) -> dict[str, int]:
    """Falha num documento é registrada e não interrompe os outros."""
    total = {"documentos": 0, "erros": 0}
    for tid, t in c.tenants.items():
        for doc in await t.notificacoes.documentos_com_push():
            total["documentos"] += 1
            try:
                await _doc(t, doc, hoje)
            except Exception:  # noqa: BLE001 - o job segue; o próximo ciclo tenta de novo
                total["erros"] += 1
                log.exception("Falha ao processar visitas de um documento (tenant=%s)", tid)
            await asyncio.sleep(pausa)
    return total


async def main() -> int:
    settings = Settings()
    configurar_logs(settings.log_nivel)
    env = {**{k: v for k, v in dotenv_values(".env").items() if v}, **os.environ}
    c = Container.montar(settings, carregar_tenants(settings.tenants_file, env))
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    assert c.store is not None
    if await c.store.incr("notif:visitas:lock", 240) > 1:  # ciclo anterior ainda rodando
        log.warning("Varredura de visitas anterior ainda em andamento; nada a fazer")
        return 0
    r = await varrer(c, hoje)
    log.info("Visitas concluídas: documentos=%d erros=%d", r["documentos"], r["erros"])
    return 1 if r["erros"] else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
