"""Job de visitas: aviso na hora do agendamento/reagendamento, sem repetir e sem avisar o que já existia."""

from datetime import date

import pytest

from app.adapters.store.memory import MemoryStore
from app.config import Settings, TenantConfig
from app.container import Container
from app.domain.models import OrdemServico
from app.jobs.visitas import varrer
from tests.fakes import CPF_ATIVO, FakeErp, FakePush

TOK = "ExponentPushToken[aaaaaaaaaaaaaaaaaaaaaa]"
T = "vips-fibra"
HOJE = date(2027, 1, 2)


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


async def test_primeira_varredura_nao_avisa_visita_existente(amb: tuple[Container, FakeErp, FakePush]) -> None:
    c, erp, push = amb
    erp.ordens[1302] = [OrdemServico(5, date(2027, 1, 20))]
    await varrer(c, HOJE, pausa=0)
    assert push.enviados == []


async def test_agendar_avisa_uma_vez_so_com_a_data(amb: tuple[Container, FakeErp, FakePush]) -> None:
    c, erp, push = amb
    await varrer(c, HOJE, pausa=0)  # base
    erp.ordens[1302] = [OrdemServico(5, date(2027, 1, 20))]
    await varrer(c, HOJE, pausa=0)
    await varrer(c, HOJE, pausa=0)
    (m,) = push.enviados
    assert m.titulo == "Visita técnica agendada" and m.corpo == "Sua visita está marcada para 20/01."
    assert m.dados["destino"] == "notificacoes"


async def test_reagendar_avisa_de_novo(amb: tuple[Container, FakeErp, FakePush]) -> None:
    c, erp, push = amb
    await varrer(c, HOJE, pausa=0)
    erp.ordens[1302] = [OrdemServico(5, date(2027, 1, 20))]
    await varrer(c, HOJE, pausa=0)
    erp.ordens[1302] = [OrdemServico(5, date(2027, 1, 22))]
    await varrer(c, HOJE, pausa=0)
    assert [m.corpo[-6:] for m in push.enviados] == ["20/01.", "22/01."]
