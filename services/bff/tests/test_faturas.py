from datetime import date

from app.services.faturas import FaturasService, menos_meses
from tests.fakes import FakeErp


def test_menos_meses_trata_fim_de_mes() -> None:
    assert menos_meses(date(2026, 8, 31), 6) == date(2026, 2, 28)
    assert menos_meses(date(2027, 1, 15), 6) == date(2026, 7, 15)


async def test_RN11_pagas_so_dos_ultimos_6_meses() -> None:
    svc = FaturasService(FakeErp())
    pagas = await svc.pagas(1302, hoje=date(2026, 12, 9))
    assert [f.id for f in pagas] == [2]  # a paga em 09/05/2026 fica de fora


async def test_abertas_ordenadas_por_vencimento() -> None:
    svc = FaturasService(FakeErp())
    assert [f.id for f in await svc.abertas(1302)] == [1]
