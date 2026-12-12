"""Adaptador do Expo Push: lotes de 100, tokens inválidos e falha de rede."""

import json

import httpx
import pytest

from app.adapters.push.expo import ExpoPush
from app.ports.push import MensagemPush, PushIndisponivel


def _msg(i: int) -> MensagemPush:
    return MensagemPush(f"ExponentPushToken[{i:022d}]", "Título", "Corpo", {"destino": "fatura"})


async def test_envia_em_lotes_de_100_e_devolve_tokens_nao_registrados() -> None:
    pedidos: list[list[dict[str, object]]] = []

    def responder(req: httpx.Request) -> httpx.Response:
        lote = json.loads(req.content)
        pedidos.append(lote)
        dados: list[dict[str, object]] = [{"status": "ok"} for _ in lote]
        if len(pedidos) == 1:
            dados[3] = {"status": "error", "details": {"error": "DeviceNotRegistered"}}
        return httpx.Response(200, json={"data": dados})

    expo = ExpoPush(transport=httpx.MockTransport(responder))
    invalidos = await expo.enviar([_msg(i) for i in range(150)])
    assert [len(p) for p in pedidos] == [100, 50]
    assert invalidos == [_msg(3).token]
    primeiro = pedidos[0][0]
    assert primeiro["to"] == _msg(0).token and primeiro["title"] == "Título"
    assert primeiro["data"] == {"destino": "fatura"}


async def test_erro_de_http_vira_push_indisponivel() -> None:
    expo = ExpoPush(transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    with pytest.raises(PushIndisponivel):
        await expo.enviar([_msg(1)])


async def test_resposta_sem_data_vira_push_indisponivel() -> None:
    expo = ExpoPush(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"x": 1})))
    with pytest.raises(PushIndisponivel):
        await expo.enviar([_msg(1)])


async def test_lista_vazia_nao_chama_a_rede() -> None:
    def nunca(req: httpx.Request) -> httpx.Response:
        raise AssertionError("não devia chamar")

    assert await ExpoPush(transport=httpx.MockTransport(nunca)).enviar([]) == []


async def test_ticket_com_details_nulo_ou_fora_do_formato_nao_estoura() -> None:
    dados = {"data": [{"status": "error", "details": None}]}
    expo = ExpoPush(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=dados)))
    assert await expo.enviar([_msg(1)]) == []
    expo = ExpoPush(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"data": ["x"]})))
    with pytest.raises(PushIndisponivel):
        await expo.enviar([_msg(1)])


async def test_resposta_com_tamanho_diferente_do_lote_vira_push_indisponivel() -> None:
    expo = ExpoPush(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"data": []})))
    with pytest.raises(PushIndisponivel):
        await expo.enviar([_msg(1)])


async def test_falha_no_segundo_lote_devolve_os_invalidos_do_primeiro_na_excecao() -> None:
    n = 0

    def responder(req: httpx.Request) -> httpx.Response:
        nonlocal n
        n += 1
        if n == 2:
            return httpx.Response(503)
        lote = json.loads(req.content)
        erro = {"status": "error", "details": {"error": "DeviceNotRegistered"}}
        dados = [erro] + [{"status": "ok"}] * (len(lote) - 1)
        return httpx.Response(200, json={"data": dados})

    expo = ExpoPush(transport=httpx.MockTransport(responder))
    with pytest.raises(PushIndisponivel) as e:
        await expo.enviar([_msg(i) for i in range(150)])
    assert e.value.invalidos == [_msg(0).token]
