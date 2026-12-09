"""Chat do app: REST, sinal interno do AbbyChat e WebSocket (T6a). Nunca registra texto de conversa nem CPF."""

from __future__ import annotations

import asyncio
import contextlib
import secrets
import time
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from app.api.deps import Sessao, sessao
from app.api.deps import container as obter_container
from app.container import Container
from app.ports.chat import ChatIndisponivel
from app.services.auth import AuthErro
from app.services.chat import ChatForaDoPiloto, ChatService, LimiteMensagens, normalizar_documento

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


def _erro(exc: Exception) -> HTTPException:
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
    await c.chat.sinalizar(tenant, doc)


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
