"""Chat do app: REST, sinal interno do AbbyChat e WebSocket (T6a). Nunca registra texto de conversa nem CPF."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import secrets
import time
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Path,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from app.api.deps import Sessao, sessao
from app.api.deps import container as obter_container
from app.container import Container
from app.domain.midia import MAX_BYTES, MAX_BYTES_AUDIO, detectar
from app.ports.chat import AnexoNaoEncontrado, AnexoRecusado, ChatIndisponivel
from app.services.auth import AuthErro
from app.services.chat import ChatForaDoPiloto, ChatService, LimiteMensagens, normalizar_documento

log = logging.getLogger(__name__)

router = APIRouter()

AUTH_TIMEOUT_S = 5.0  # o token vai no primeiro frame (na URL ele cairia em logs); sem ele, a conexão é fechada


class MensagemEntrada(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)
    client_msg_id: str = Field(min_length=8, max_length=64)


class SinalEntrada(BaseModel):
    cpfcnpj: str
    tenant: str | None = None


def _chat(c: Container) -> ChatService:
    if c.chat is None:
        raise HTTPException(503, detail={"codigo": "CHAT_INDISPONIVEL"})
    return c.chat


_RECUSAS = {"TIPO_NAO_SUPORTADO": 415, "ARQUIVO_GRANDE": 413, "COTA_DIARIA": 429}


def _erro(exc: Exception) -> HTTPException:
    if isinstance(exc, AnexoRecusado):
        return HTTPException(_RECUSAS.get(exc.codigo, 502), detail={"codigo": exc.codigo})
    if isinstance(exc, AnexoNaoEncontrado):
        return HTTPException(404, detail={"codigo": "ANEXO_NAO_ENCONTRADO"})
    if isinstance(exc, ChatForaDoPiloto):
        return HTTPException(403, detail={"codigo": "CHAT_INDISPONIVEL"})
    if isinstance(exc, LimiteMensagens):
        return HTTPException(429, detail={"codigo": "LIMITE_DE_MENSAGENS"}, headers={"Retry-After": "60"})
    return HTTPException(502, detail={"codigo": "CHAT_INDISPONIVEL"})  # ChatIndisponivel


@router.post("/v1/chat/mensagens", status_code=202)
async def enviar(
    entrada: MensagemEntrada, s: Annotated[Sessao, Depends(sessao)], c: Annotated[Container, Depends(obter_container)]
) -> dict[str, bool]:
    chat = _chat(c)
    try:
        # o documento vem SEMPRE da sessão, nunca do corpo
        await chat.enviar(s.tenant, s.documento, entrada.texto, entrada.client_msg_id)
    except (ChatForaDoPiloto, LimiteMensagens, ChatIndisponivel) as exc:
        raise _erro(exc) from None
    return {"ok": True}


@router.get("/v1/chat/mensagens")
async def historico(
    s: Annotated[Sessao, Depends(sessao)],
    c: Annotated[Container, Depends(obter_container)],
    apos: Annotated[int, Query(ge=0)] = 0,
    limite: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[dict[str, Any]]:
    chat = _chat(c)
    try:
        return await chat.historico(s.documento, apos, limite)
    except (ChatForaDoPiloto, ChatIndisponivel) as exc:
        raise _erro(exc) from None


@router.post("/v1/chat/anexos", status_code=202)
async def anexar(
    s: Annotated[Sessao, Depends(sessao)],
    c: Annotated[Container, Depends(obter_container)],
    client_msg_id: Annotated[str, Form(min_length=8, max_length=64)],
    file: Annotated[UploadFile, File()],
    legenda: Annotated[str | None, Form(max_length=500)] = None,
) -> dict[str, bool]:
    """Envia imagem, PDF ou áudio. O tipo vem dos BYTES (o MIME e o nome enviados não valem); o documento, da sessão."""
    chat = _chat(c)
    dados = await file.read(MAX_BYTES + 1)  # nunca carrega mais que o teto
    tipo = detectar(dados)
    if tipo is None:
        raise HTTPException(415, detail={"codigo": "TIPO_NAO_SUPORTADO"})
    if len(dados) > (MAX_BYTES_AUDIO if tipo.categoria == "audio" else MAX_BYTES):
        raise HTTPException(413, detail={"codigo": "ARQUIVO_GRANDE"})
    nome = (file.filename or "arquivo").replace("\\", "/").rsplit("/", 1)[-1][:120]
    try:
        await chat.anexar(s.tenant, s.documento, legenda, client_msg_id, nome, dados, tipo.mime)
    except (ChatForaDoPiloto, LimiteMensagens, ChatIndisponivel, AnexoRecusado) as exc:
        raise _erro(exc) from None
    return {"ok": True}


@router.get("/v1/chat/anexos/{mensagem_id}/{indice}")
async def baixar_anexo(
    mensagem_id: Annotated[int, Path(ge=1)],
    indice: Annotated[int, Path(ge=0, le=50)],
    s: Annotated[Sessao, Depends(sessao)],
    c: Annotated[Container, Depends(obter_container)],
) -> StreamingResponse:
    """Baixa um anexo do histórico do PRÓPRIO assinante, em stream. Só repassa tipos da lista fechada."""
    chat = _chat(c)
    try:
        arq = await chat.baixar_anexo(s.documento, mensagem_id, indice)
    except (ChatForaDoPiloto, ChatIndisponivel, AnexoNaoEncontrado) as exc:
        raise _erro(exc) from None
    cab = {
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, max-age=3600",
        "Content-Disposition": "inline",
    }
    if arq.tamanho > 0:
        cab["Content-Length"] = str(arq.tamanho)
    return StreamingResponse(arq.iterar(), media_type=arq.tipo, headers=cab, background=BackgroundTask(arq.fechar))


@router.post("/internal/chat/saida", status_code=204, include_in_schema=False)
async def sinal(
    entrada: SinalEntrada,
    request: Request,
    x_chat_key: Annotated[str | None, Header()] = None,
) -> None:
    """Chamado só pelo AbbyChat, pela rede interna (o Nginx público bloqueia /internal/). Sinal sem texto."""
    c: Container = request.app.state.container
    if c.chat is None or not c.chat_callback_key:
        raise HTTPException(404, detail={"codigo": "NAO_ENCONTRADO"})
    if not secrets.compare_digest((x_chat_key or "").encode(), c.chat_callback_key.encode()):
        raise HTTPException(401, detail={"codigo": "CHAVE_INVALIDA"})
    doc = normalizar_documento(entrada.cpfcnpj)
    tenant = entrada.tenant or (next(iter(c.tenants)) if len(c.tenants) == 1 else None)
    if doc is None or tenant not in c.tenants:
        raise HTTPException(422, detail={"codigo": "ENTRADA_INVALIDA"})
    ouvintes = await c.chat.sinalizar(tenant, doc)
    n = c.tenants[tenant].notificacoes
    # RF-054: com o chat aberto o app já recebeu o sinal; senão avisa por push (sem o texto, ADR-0009), 1 a cada 5 min
    if ouvintes == 0 and await n.primeira_vez(doc, "chat", 300):
        try:
            await n.notificar(doc, "chat", "Suporte", "Você recebeu uma resposta do suporte.", "suporte")
        except Exception:  # noqa: BLE001 - o sinal já foi publicado; falha de push não pode virar 500 para o AbbyChat
            log.exception("Falha ao notificar nova resposta do chat (tenant=%s)", tenant)


async def _fechar(ws: WebSocket, codigo: int) -> None:
    with contextlib.suppress(RuntimeError):  # já fechado pelo cliente
        await ws.close(code=codigo)


@router.websocket("/v1/chat/ws")
async def chat_ws(ws: WebSocket, tenant: str = "") -> None:
    await ws.accept()
    c: Container = ws.app.state.container
    try:
        frame = await asyncio.wait_for(ws.receive_json(), AUTH_TIMEOUT_S)
    except (TimeoutError, ValueError, WebSocketDisconnect):
        return await _fechar(ws, 4401)
    token = frame.get("token") if isinstance(frame, dict) and frame.get("tipo") == "auth" else None
    servicos = c.tenants.get(tenant)
    if not isinstance(token, str) or servicos is None:
        return await _fechar(ws, 4401)
    try:
        dados = servicos.auth.decodificar(token)
    except AuthErro:
        return await _fechar(ws, 4401)
    familia = str(dados.get("fam", ""))
    if dados.get("ten") != tenant or not familia or not await servicos.auth.familia_ativa(familia):
        return await _fechar(ws, 4401)
    documento = str(dados["sub"])
    if c.chat is None or not c.chat.liberado(documento):
        return await _fechar(ws, 4403)
    expira = float(str(dados["exp"]))

    async with c.chat.assinar(tenant, documento) as sinais:  # assina ANTES do "pronto": nenhum sinal se perde
        await ws.send_json({"tipo": "pronto"})

        async def ler() -> None:
            while True:
                msg = await ws.receive_json()
                if isinstance(msg, dict) and msg.get("tipo") == "ping":
                    await ws.send_json({"tipo": "pong"})

        async def empurrar() -> None:
            async for _ in sinais:
                await ws.send_json({"tipo": "nova_mensagem"})

        async def vencer() -> None:
            await asyncio.sleep(max(0.0, expira - time.time()))

        tarefas = {
            asyncio.create_task(ler()): "leitura",
            asyncio.create_task(empurrar()): "sinal",
            asyncio.create_task(vencer()): "expirou",
        }
        try:
            feitas, _ = await asyncio.wait(tarefas, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for t in tarefas:
                t.cancel()
            await asyncio.gather(*tarefas, return_exceptions=True)
        if any(tarefas[t] == "expirou" for t in feitas):
            await _fechar(ws, 4401)  # o app renova o token e reconecta
