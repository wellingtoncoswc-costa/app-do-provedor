"""Adaptadores do chat: cliente HTTP do AbbyChat e pub/sub (memória)."""

import asyncio
import json

import httpx
import pytest
import respx

from app.adapters.abbychat.chat import AbbyChatChat
from app.adapters.pubsub.memoria import MemoriaPubsub
from app.ports.chat import ChatIndisponivel

URL = "http://abbychat.interno:8000"
CPF = "52998224725"


@pytest.fixture
def chat() -> AbbyChatChat:
    return AbbyChatChat(URL, "chave-do-chat", httpx.AsyncClient())


async def test_publicar_devolve_quantos_ouvintes_receberam() -> None:
    ps = MemoriaPubsub()
    assert await ps.publicar("c", "x") == 0
    async with ps.assinar("c"):
        assert await ps.publicar("c", "x") == 1


@respx.mock
async def test_enviar_posta_o_documento_o_texto_e_a_chave(chat: AbbyChatChat) -> None:
    rota = respx.post(f"{URL}/internal/app-chat/message").mock(
        return_value=httpx.Response(200, json={"conversation_id": 7, "message_id": 100, "duplicada": False})
    )
    await chat.enviar(CPF, "Maria", "oi, preciso de ajuda", "abcdef123456")
    req = rota.calls[0].request
    assert req.headers["X-App-Key"] == "chave-do-chat"
    assert json.loads(req.content) == {
        "cpfcnpj": CPF,
        "nome": "Maria",
        "texto": "oi, preciso de ajuda",
        "client_msg_id": "abcdef123456",
    }


@respx.mock
@pytest.mark.parametrize("status", [401, 404, 422, 500, 503])
async def test_erro_do_abbychat_vira_chat_indisponivel_sem_vazar_texto_nem_cpf(chat: AbbyChatChat, status: int) -> None:
    respx.post(f"{URL}/internal/app-chat/message").mock(return_value=httpx.Response(status, json={"detail": "x"}))
    with pytest.raises(ChatIndisponivel) as e:
        await chat.enviar(CPF, None, "texto sigiloso do assinante", "abcdef123456")
    assert "sigiloso" not in str(e.value) and CPF not in str(e.value)


@respx.mock
async def test_rede_fora_vira_chat_indisponivel(chat: AbbyChatChat) -> None:
    respx.post(f"{URL}/internal/app-chat/message").mock(side_effect=httpx.ConnectError(f"falhou {CPF}"))
    with pytest.raises(ChatIndisponivel) as e:
        await chat.enviar(CPF, None, "oi", "abcdef123456")
    assert CPF not in str(e.value) and e.value.__cause__ is None


@respx.mock
async def test_historico_passa_documento_apos_e_limite_e_filtra_os_campos(chat: AbbyChatChat) -> None:
    rota = respx.get(f"{URL}/internal/app-chat/messages").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": 6,
                    "autor": "ia",
                    "texto": "olá",
                    "criada_em": "2026-12-09T12:00:00",
                    "anexos": [],
                    "campo_extra": "x",
                },
            ],
        )
    )
    out = await chat.historico(CPF, 5, 20)
    req = rota.calls[0].request
    assert req.url.params["cpfcnpj"] == CPF and req.url.params["apos"] == "5" and req.url.params["limite"] == "20"
    assert req.headers["X-App-Key"] == "chave-do-chat"
    assert out == [{"id": 6, "autor": "ia", "texto": "olá", "criada_em": "2026-12-09T12:00:00Z", "anexos": []}]


@respx.mock
async def test_historico_com_resposta_fora_do_formato_e_chat_indisponivel(chat: AbbyChatChat) -> None:
    respx.get(f"{URL}/internal/app-chat/messages").mock(return_value=httpx.Response(200, json={"nao": "e lista"}))
    with pytest.raises(ChatIndisponivel):
        await chat.historico(CPF, 0, 50)


async def test_pubsub_entrega_so_para_quem_assinou_o_canal() -> None:
    ps = MemoriaPubsub()
    recebidos: list[str] = []

    async def ouvir(canal: str) -> None:
        async with ps.assinar(canal) as fila:
            recebidos.append(await asyncio.wait_for(fila.__anext__(), 1))

    a = asyncio.create_task(ouvir("canal-a"))
    await asyncio.sleep(0.05)
    await ps.publicar("canal-b", "para-b")  # ninguém assinou: não pode chegar em "a"
    await ps.publicar("canal-a", "para-a")
    await a
    assert recebidos == ["para-a"]


async def test_pubsub_entrega_a_todas_as_conexoes_do_mesmo_canal() -> None:
    ps = MemoriaPubsub()
    recebidos: list[str] = []

    async def ouvir() -> None:
        async with ps.assinar("c") as fila:
            recebidos.append(await asyncio.wait_for(fila.__anext__(), 1))

    tarefas = [asyncio.create_task(ouvir()) for _ in range(3)]
    await asyncio.sleep(0.05)
    await ps.publicar("c", "x")
    await asyncio.gather(*tarefas)
    assert recebidos == ["x", "x", "x"]


def test_criada_em_sem_fuso_vira_utc_e_com_fuso_fica_igual() -> None:
    from app.adapters.abbychat.chat import _como_utc

    assert _como_utc("2026-12-15T08:20:00") == "2026-12-15T08:20:00Z"
    assert _como_utc("2026-12-15T08:20:00.123456") == "2026-12-15T08:20:00.123456Z"
    assert _como_utc("2026-12-15T08:20:00+00:00") == "2026-12-15T08:20:00+00:00"
    assert _como_utc(None) is None and _como_utc("lixo") == "lixo"
