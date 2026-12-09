"""Adaptador do AbbyChat para mídia: upload multipart, download em stream e filtro dos campos."""

import httpx
import pytest
import respx

from app.adapters.abbychat.chat import AbbyChatChat
from app.ports.chat import AnexoNaoEncontrado, AnexoRecusado, ChatIndisponivel

URL = "http://abbychat.interno:8000"
CPF = "52998224725"
JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"x" * 40


@pytest.fixture
def chat() -> AbbyChatChat:
    return AbbyChatChat(URL, "chave-do-chat", httpx.AsyncClient())


@respx.mock
async def test_upload_envia_multipart_com_documento_chave_legenda_e_arquivo(chat: AbbyChatChat) -> None:
    rota = respx.post(f"{URL}/internal/app-chat/media").mock(return_value=httpx.Response(200, json={"message_id": 1}))
    await chat.enviar_anexo(CPF, "minha legenda", "abcdef123456", "foto.jpg", JPEG, "image/jpeg")
    req = rota.calls[0].request
    corpo = req.content
    assert req.headers["X-App-Key"] == "chave-do-chat" and req.headers["content-type"].startswith("multipart/form-data")
    for trecho in (CPF.encode(), b"abcdef123456", b"minha legenda", b'filename="foto.jpg"', JPEG):
        assert trecho in corpo


@respx.mock
@pytest.mark.parametrize(
    "status,esperado", [(415, "TIPO_NAO_SUPORTADO"), (413, "ARQUIVO_GRANDE"), (429, "COTA_DIARIA")]
)
async def test_recusas_do_abbychat_viram_anexo_recusado_com_codigo(
    chat: AbbyChatChat, status: int, esperado: str
) -> None:
    respx.post(f"{URL}/internal/app-chat/media").mock(return_value=httpx.Response(status, json={"detail": "x"}))
    with pytest.raises(AnexoRecusado) as e:
        await chat.enviar_anexo(CPF, None, "abcdef123456", "a.jpg", JPEG, "image/jpeg")
    assert e.value.codigo == esperado


@respx.mock
@pytest.mark.parametrize("status", [401, 404, 422, 500, 503])
async def test_outros_erros_viram_chat_indisponivel_sem_vazar_nome_nem_documento(
    chat: AbbyChatChat, status: int
) -> None:
    respx.post(f"{URL}/internal/app-chat/media").mock(return_value=httpx.Response(status))
    with pytest.raises(ChatIndisponivel) as e:
        await chat.enviar_anexo(CPF, "legenda-sigilosa", "abcdef123456", "documento-secreto.jpg", JPEG, "image/jpeg")
    assert CPF not in str(e.value) and "secreto" not in str(e.value) and "sigilosa" not in str(e.value)


@respx.mock
async def test_download_devolve_tipo_tamanho_e_os_bytes_em_stream(chat: AbbyChatChat) -> None:
    rota = respx.get(f"{URL}/internal/app-chat/media/10/2").mock(
        return_value=httpx.Response(
            200, content=JPEG, headers={"content-type": "image/jpeg", "content-length": str(len(JPEG))}
        )
    )
    arq = await chat.baixar_anexo(CPF, 10, 2)
    try:
        assert (arq.tipo, arq.tamanho) == ("image/jpeg", len(JPEG))
        assert b"".join([c async for c in arq.iterar()]) == JPEG
    finally:
        await arq.fechar()
    req = rota.calls[0].request
    assert req.url.params["cpfcnpj"] == CPF and req.headers["X-App-Key"] == "chave-do-chat"


@respx.mock
async def test_download_404_vira_anexo_nao_encontrado(chat: AbbyChatChat) -> None:
    respx.get(f"{URL}/internal/app-chat/media/10/0").mock(return_value=httpx.Response(404))
    with pytest.raises(AnexoNaoEncontrado):
        await chat.baixar_anexo(CPF, 10, 0)


@respx.mock
@pytest.mark.parametrize("tipo", ["text/html", "image/svg+xml", "application/zip", "application/octet-stream", ""])
async def test_download_com_content_type_fora_da_lista_nunca_e_repassado(chat: AbbyChatChat, tipo: str) -> None:
    respx.get(f"{URL}/internal/app-chat/media/10/0").mock(
        return_value=httpx.Response(200, content=b"<html>", headers={"content-type": tipo})
    )
    with pytest.raises(ChatIndisponivel):
        await chat.baixar_anexo(CPF, 10, 0)


@respx.mock
async def test_download_gigante_e_recusado_pelo_content_length(chat: AbbyChatChat) -> None:
    respx.get(f"{URL}/internal/app-chat/media/10/0").mock(
        return_value=httpx.Response(
            200, content=b"x", headers={"content-type": "application/pdf", "content-length": str(30 * 1024 * 1024)}
        )
    )
    with pytest.raises(ChatIndisponivel):
        await chat.baixar_anexo(CPF, 10, 0)


@respx.mock
async def test_historico_so_deixa_passar_os_campos_conhecidos_do_anexo(chat: AbbyChatChat) -> None:
    respx.get(f"{URL}/internal/app-chat/messages").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "id": 1,
                    "autor": "ia",
                    "texto": "",
                    "criada_em": None,
                    "anexos": [
                        {
                            "indice": 0,
                            "tipo": "image",
                            "nome": "f.jpg",
                            "mime": "image/jpeg",
                            "tamanho_bytes": 5,
                            "disponivel": True,
                            "url": "/api/static/media/uuid.jpg",
                            "code": "000201PIX",
                        },
                    ],
                },
            ],
        )
    )
    anexo = (await chat.historico(CPF, 0, 50))[0]["anexos"][0]
    assert anexo == {
        "indice": 0,
        "tipo": "image",
        "nome": "f.jpg",
        "mime": "image/jpeg",
        "tamanho_bytes": 5,
        "disponivel": True,
    }
