"""Histórico de testes de velocidade por contrato (T8, RF-034, RN-35)."""

import pytest

from app.adapters.store.memory import MemoryStore
from app.services.velocidade import LimiteDeTestes, VelocidadeService


def _svc(max_por_hora: int = 10) -> tuple[VelocidadeService, list[float]]:
    relogio = [1_000_000.0]
    return VelocidadeService(MemoryStore(), "vips", agora=lambda: relogio[0], max_por_hora=max_por_hora), relogio


async def _reg(svc: VelocidadeService, contrato: int = 1302, down: float = 100.0) -> object:
    return await svc.registrar(contrato, download_mbps=down, upload_mbps=50.0, latencia_ms=5.0, jitter_ms=1.0)


async def test_registra_e_lista_do_mais_recente_para_o_mais_antigo() -> None:
    svc, relogio = _svc()
    a = await svc.registrar(1302, download_mbps=480.5, upload_mbps=240.1, latencia_ms=8.2, jitter_ms=1.1)
    relogio[0] += 60
    b = await svc.registrar(1302, download_mbps=470.0, upload_mbps=230.0, latencia_ms=9.0, jitter_ms=2.0)
    itens = await svc.listar(1302)
    assert [i.id for i in itens] == [b.id, a.id]
    assert itens[1].download_mbps == 480.5 and itens[1].em == 1_000_000 and itens[0].em == 1_000_060


async def test_historico_e_por_contrato() -> None:
    svc, _ = _svc()
    await _reg(svc)
    assert await svc.listar(999) == []


async def test_lista_devolve_no_maximo_30() -> None:
    svc, _ = _svc(max_por_hora=1000)
    for i in range(35):
        await _reg(svc, 7, float(i + 1))
    itens = await svc.listar(7)
    assert len(itens) == 30 and itens[0].download_mbps == 35.0


async def test_guarda_no_maximo_200_itens() -> None:
    svc, _ = _svc(max_por_hora=1000)
    for i in range(205):
        await _reg(svc, 7, float(i + 1))
    assert len(await svc.listar(7, limite=500)) == 200


async def test_limite_de_10_testes_por_hora_por_contrato() -> None:
    svc, _ = _svc()
    for _ in range(10):
        await _reg(svc)
    with pytest.raises(LimiteDeTestes):
        await _reg(svc)
    await _reg(svc, 1303)  # outro contrato não é afetado


async def test_excluir_apaga_o_historico_dos_contratos() -> None:
    svc, _ = _svc()
    await _reg(svc, 1)
    await _reg(svc, 2)
    await svc.excluir([1, 2])
    assert await svc.listar(1) == [] and await svc.listar(2) == []


async def test_excluir_zera_tambem_o_contador_de_limite() -> None:
    svc, _ = _svc(max_por_hora=1)
    await _reg(svc, 1)
    await svc.excluir([1])
    await _reg(svc, 1)  # não cai no limite: o contador foi apagado


async def test_testes_com_mais_de_12_meses_nao_aparecem() -> None:
    svc, relogio = _svc()
    await _reg(svc, 1302, 111.0)
    relogio[0] += 366 * 24 * 3600
    await _reg(svc, 1302, 222.0)
    assert [i.download_mbps for i in await svc.listar(1302)] == [222.0]


async def test_item_ilegivel_e_ignorado_sem_derrubar_a_listagem() -> None:
    svc, _ = _svc()
    await _reg(svc, 1302, 111.0)
    await svc._store.lpush("vel:vips:historico:1302", '{"formato": "antigo"}', 200, 60)  # type: ignore[attr-defined]
    await svc._store.lpush("vel:vips:historico:1302", "não é json", 200, 60)  # type: ignore[attr-defined]
    assert [i.download_mbps for i in await svc.listar(1302)] == [111.0]


async def test_guarda_comodo_sinal_e_banda() -> None:
    svc, _ = _svc()
    await svc.registrar(
        1302,
        download_mbps=300.0,
        upload_mbps=100.0,
        latencia_ms=6.0,
        jitter_ms=1.0,
        comodo="  Sala ",
        sinal_dbm=-58,
        banda_ghz=5.0,
    )
    (t,) = await svc.listar(1302)
    assert (t.comodo, t.sinal_dbm, t.banda_ghz) == ("Sala", -58, 5.0)


async def test_comodo_em_branco_vira_none() -> None:
    svc, _ = _svc()
    await svc.registrar(1302, download_mbps=1.0, upload_mbps=1.0, latencia_ms=1.0, jitter_ms=1.0, comodo="   ")
    assert (await svc.listar(1302))[0].comodo is None


async def test_registro_antigo_sem_os_campos_novos_ainda_le() -> None:
    svc, _ = _svc()
    antigo = (
        '{"id": "abc", "em": 1000000, "download_mbps": 9.0, "upload_mbps": 4.0, "latencia_ms": 5.0, "jitter_ms": 1.0}'
    )
    await svc._store.lpush("vel:vips:historico:1302", antigo, 200, 60)  # type: ignore[attr-defined]
    (t,) = await svc.listar(1302)
    assert (t.download_mbps, t.comodo, t.sinal_dbm, t.banda_ghz) == (9.0, None, None, None)
