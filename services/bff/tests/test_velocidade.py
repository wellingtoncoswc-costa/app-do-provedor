"""Histórico de testes de velocidade por contrato (T8, RF-034, RN-35)."""

import pytest

from app.adapters.store.memory import MemoryStore
from app.services.velocidade import LimiteDeTestes, VelocidadeService


def _svc() -> tuple[VelocidadeService, list[float]]:
    relogio = [1000.0]
    return VelocidadeService(MemoryStore(), "vips", agora=lambda: relogio[0]), relogio


async def test_registra_e_lista_do_mais_recente_para_o_mais_antigo() -> None:
    svc, relogio = _svc()
    a = await svc.registrar(1302, 480.5, 240.1, 8.2, 1.1)
    relogio[0] += 60
    b = await svc.registrar(1302, 470.0, 230.0, 9.0, 2.0)
    itens = await svc.listar(1302)
    assert [i.id for i in itens] == [b.id, a.id]
    assert itens[1].download_mbps == 480.5 and itens[1].em == 1000 and itens[0].em == 1060


async def test_historico_e_por_contrato() -> None:
    svc, _ = _svc()
    await svc.registrar(1302, 1, 1, 1, 0)
    assert await svc.listar(999) == []


async def test_lista_devolve_no_maximo_30() -> None:
    svc, _ = _svc()
    for i in range(35):
        await svc.registrar(7, float(i + 1), 1, 1, 0, limitar=False)
    itens = await svc.listar(7)
    assert len(itens) == 30 and itens[0].download_mbps == 35.0


async def test_guarda_no_maximo_200_itens() -> None:
    svc, _ = _svc()
    for i in range(205):
        await svc.registrar(7, float(i + 1), 1, 1, 0, limitar=False)
    assert len(await svc.listar(7, limite=500)) == 200


async def test_limite_de_10_testes_por_hora_por_contrato() -> None:
    svc, _ = _svc()
    for _ in range(10):
        await svc.registrar(1302, 100, 50, 5, 1)
    with pytest.raises(LimiteDeTestes):
        await svc.registrar(1302, 100, 50, 5, 1)
    await svc.registrar(1303, 100, 50, 5, 1)  # outro contrato não é afetado


async def test_excluir_apaga_o_historico_dos_contratos() -> None:
    svc, _ = _svc()
    await svc.registrar(1, 1, 1, 1, 0)
    await svc.registrar(2, 1, 1, 1, 0)
    await svc.excluir([1, 2])
    assert await svc.listar(1) == [] and await svc.listar(2) == []
