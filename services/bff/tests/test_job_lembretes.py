"""Job de lembretes: fatura gerada, D-3 e D0, sem repetir e sem avisar o histórico (T11)."""

from datetime import date

import pytest

from app.adapters.store.memory import MemoryStore
from app.config import Settings, TenantConfig
from app.container import Container
from app.domain.models import Fatura, OrdemServico, SituacaoFatura
from app.jobs.lembretes import varrer
from tests.fakes import CPF_ATIVO, FakeErp, FakePush, fatura

TOK = "ExponentPushToken[aaaaaaaaaaaaaaaaaaaaaa]"
T = "vips-fibra"


@pytest.fixture
async def amb() -> tuple[Container, FakeErp, FakePush]:
    erp, push = FakeErp(), FakePush()
    c = Container.montar(
        Settings(jwt_secret="x" * 40),
        {T: TenantConfig(T, "Vip's", "https://sgp.invalid", "app", "tok")},
        store=MemoryStore(),
        erps={T: erp},
        push=push,
    )
    await c.tenants[T].notificacoes.registrar_token(CPF_ATIVO, "f1", TOK, "android")
    return c, erp, push


async def test_primeira_varredura_nao_avisa_faturas_antigas(amb: tuple[Container, FakeErp, FakePush]) -> None:
    c, _, push = amb
    r = await varrer(c, date(2027, 1, 1), pausa=0)  # fatura 1 vence em 10/01: nem D-3 nem D0
    assert push.enviados == [] and r["documentos"] == 1


async def test_fatura_nova_depois_da_base_gera_aviso_uma_vez(amb: tuple[Container, FakeErp, FakePush]) -> None:
    c, erp, push = amb
    await varrer(c, date(2027, 1, 1), pausa=0)
    erp.faturas[1302].append(fatura(9, SituacaoFatura.ABERTA, date(2027, 2, 1)))
    await varrer(c, date(2027, 1, 2), pausa=0)
    await varrer(c, date(2027, 1, 2), pausa=0)
    (m,) = push.enviados
    assert m.titulo == "Nova fatura disponível" and "01/02" in m.corpo and m.dados["destino"] == "fatura"


async def test_d_menos_3_e_d0_uma_vez_cada(amb: tuple[Container, FakeErp, FakePush]) -> None:
    c, _, push = amb
    await varrer(c, date(2027, 1, 7), pausa=0)  # base + D-3 da fatura 1 (vence 10/01)
    await varrer(c, date(2027, 1, 7), pausa=0)  # repetida: nada
    assert [m.titulo for m in push.enviados] == ["Fatura vence em 3 dias"]
    await varrer(c, date(2027, 1, 10), pausa=0)
    assert [m.titulo for m in push.enviados] == ["Fatura vence em 3 dias", "Sua fatura vence hoje"]


async def test_paga_ou_vencida_nao_recebe_lembrete(amb: tuple[Container, FakeErp, FakePush]) -> None:
    c, erp, push = amb
    erp.faturas[1302] = [
        fatura(1, SituacaoFatura.PAGA, date(2027, 1, 10), date(2027, 1, 5)),
        fatura(2, SituacaoFatura.ABERTA, date(2027, 1, 1)),  # já vencida: sem D-3 nem D0
    ]
    await varrer(c, date(2027, 1, 10), pausa=0)  # base
    await varrer(c, date(2027, 1, 10), pausa=0)
    assert push.enviados == []


async def test_erro_do_sgp_num_documento_nao_marca_nada_e_nao_derruba_o_job(
    amb: tuple[Container, FakeErp, FakePush],
) -> None:
    c, erp, push = amb
    original = erp.listar_faturas

    async def quebrado(contrato_id: int) -> list[Fatura]:
        raise RuntimeError("sgp fora")

    erp.listar_faturas = quebrado  # type: ignore[method-assign]
    r = await varrer(c, date(2027, 1, 7), pausa=0)
    assert r["erros"] == 1 and push.enviados == []
    erp.listar_faturas = original  # type: ignore[method-assign]
    await varrer(c, date(2027, 1, 7), pausa=0)  # o SGP voltou: ainda dá tempo do D-3
    assert [m.titulo for m in push.enviados] == ["Fatura vence em 3 dias"]


async def test_documento_sem_aparelho_ativo_nao_chama_o_sgp(amb: tuple[Container, FakeErp, FakePush]) -> None:
    c, erp, push = amb
    await c.tenants[T].notificacoes.remover_token(CPF_ATIVO, "f1")
    chamadas: list[int] = []
    original = erp.listar_faturas

    async def espiar(contrato_id: int) -> list[Fatura]:
        chamadas.append(contrato_id)
        return await original(contrato_id)

    erp.listar_faturas = espiar  # type: ignore[method-assign]
    r = await varrer(c, date(2027, 1, 7), pausa=0)
    assert chamadas == [] and r["documentos"] == 0 and push.enviados == []


async def test_falha_no_meio_da_base_nao_vira_aviso_em_massa_na_proxima(
    amb: tuple[Container, FakeErp, FakePush],
) -> None:
    c, erp, push = amb
    n = c.tenants[T].notificacoes
    original = n.notificar

    async def quebra(*a: object, **k: object) -> object:
        raise RuntimeError("redis caiu")

    n.notificar = quebra  # type: ignore[method-assign]
    r = await varrer(c, date(2027, 1, 7), pausa=0)  # D-3 tenta avisar e quebra, depois da marca do D-3
    assert r["erros"] == 1
    n.notificar = original  # type: ignore[method-assign]
    await varrer(c, date(2027, 1, 7), pausa=0)  # base ainda não foi gravada: continua sendo base, sem "nova fatura"
    assert [m.titulo for m in push.enviados] == []


async def test_varredura_reenvia_o_push_que_o_expo_recusou(amb: tuple[Container, FakeErp, FakePush]) -> None:
    c, _, push = amb
    push.fora = True
    await varrer(c, date(2027, 1, 7), pausa=0)  # D-3: grava na central, Expo fora
    assert push.enviados == []
    push.fora = False
    r = await varrer(c, date(2027, 1, 7), pausa=0)  # 2ª execução do dia (15h)
    assert r["reenviados"] == 1 and [m.titulo for m in push.enviados] == ["Fatura vence em 3 dias"]


async def test_visita_avisa_uma_vez_e_reagendar_avisa_de_novo(amb: tuple[Container, FakeErp, FakePush]) -> None:
    c, erp, push = amb
    await varrer(c, date(2027, 1, 1), pausa=0)  # base
    passada = OrdemServico(6, date(2026, 12, 1), None)
    erp.ordens[1302] = [OrdemServico(5, date(2027, 1, 20), "14:30"), passada]
    await varrer(c, date(2027, 1, 2), pausa=0)
    await varrer(c, date(2027, 1, 2), pausa=0)
    (m,) = push.enviados
    assert (
        m.titulo == "Visita técnica agendada" and "20/01 às 14:30" in m.corpo and m.dados["destino"] == "notificacoes"
    )
    erp.ordens[1302] = [OrdemServico(5, date(2027, 1, 22), None)]
    await varrer(c, date(2027, 1, 3), pausa=0)
    assert len(push.enviados) == 2 and "22/01" in push.enviados[1].corpo


async def test_primeira_varredura_nao_avisa_visita_existente(amb: tuple[Container, FakeErp, FakePush]) -> None:
    c, erp, push = amb
    erp.ordens[1302] = [OrdemServico(5, date(2027, 1, 20), None)]
    await varrer(c, date(2027, 1, 1), pausa=0)
    assert push.enviados == []
