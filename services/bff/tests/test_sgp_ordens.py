"""SgpClient.listar_ordens_agendadas: só OS aberta/pendente, a partir de hoje; encerrada nem é pedida."""

from datetime import date

import httpx

from app.adapters.sgp.client import SgpClient


async def test_consulta_so_status_0_e_3_a_partir_de_hoje() -> None:
    pedidos: list[dict[str, str]] = []

    def responder(req: httpx.Request) -> httpx.Response:
        dados = dict(x.split("=") for x in req.content.decode().split("&"))
        pedidos.append(dados)
        item = {"id": 7, "data_agendamento": "2027-01-20"}  # a mesma OS nos dois status: sem duplicar
        return httpx.Response(200, json={"ordens_servicos": [item, {"id": 8, "data_agendamento": None}]})

    http = httpx.AsyncClient(transport=httpx.MockTransport(responder))
    ordens = await SgpClient("https://sgp.invalid", "app", "tok", http).listar_ordens_agendadas(1, date(2027, 1, 2))
    assert [p["status"] for p in pedidos] == ["0", "3"]
    assert pedidos[0]["data_agendamento_inicio"] == "2027-01-02" and pedidos[0]["data_agendamento_fim"] == "2028-01-02"
    assert [(o.id, o.agendada_para) for o in ordens] == [(7, date(2027, 1, 20))]
