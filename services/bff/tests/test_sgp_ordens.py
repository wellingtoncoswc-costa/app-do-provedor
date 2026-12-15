"""SgpClient.listar_ordens_agendadas: só visita com data, não encerrada."""

import httpx

from app.adapters.sgp.client import SgpClient


async def test_filtra_encerrada_e_sem_data() -> None:
    corpo = {
        "ordens_servicos": [
            {"id": 1, "status_id": 0, "data_agendamento": "2027-01-20", "hora_agendamento": "14:30:00"},
            {"id": 2, "status_id": 1, "data_agendamento": "2027-01-20"},  # encerrada
            {"id": 3, "status_id": 0, "data_agendamento": None},
            {"id": 4, "status_id": 3, "data_agendamento": "2027-01-21", "data_finalizacao": "2027-01-22"},
            {"id": 5, "status_id": 2, "data_agendamento": "2027-01-21", "hora_agendamento": None},
        ]
    }
    http = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=corpo)))
    ordens = await SgpClient("https://sgp.invalid", "app", "tok", http).listar_ordens_agendadas(1)
    assert [(o.id, o.hora) for o in ordens] == [(1, "14:30"), (5, None)]
