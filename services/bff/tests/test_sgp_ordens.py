"""SgpClient.listar_ordens_agendadas: só OS aberta, a partir de hoje; as demais nem são pedidas."""

from datetime import date

import httpx

from app.adapters.sgp.client import SgpClient


async def test_consulta_so_status_0_a_partir_de_hoje() -> None:
    pedidos: list[dict[str, str]] = []

    def responder(req: httpx.Request) -> httpx.Response:
        pedidos.append(dict(x.split("=") for x in req.content.decode().split("&")))
        return httpx.Response(
            200,
            json={
                "ordens_servicos": [{"id": 7, "data_agendamento": "2027-01-20"}, {"id": 8, "data_agendamento": None}]
            },
        )

    http = httpx.AsyncClient(transport=httpx.MockTransport(responder))
    ordens = await SgpClient("https://sgp.invalid", "app", "tok", http).listar_ordens_agendadas(1, date(2027, 1, 2))
    assert len(pedidos) == 1 and pedidos[0]["status"] == "0"
    assert pedidos[0]["data_agendamento_inicio"] == "2027-01-02" and pedidos[0]["data_agendamento_fim"] == "2028-01-02"
    assert [(o.id, o.agendada_para) for o in ordens] == [(7, date(2027, 1, 20))]
