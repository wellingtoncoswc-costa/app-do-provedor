"""Rotas do app para push, central de notificações e preferências (T11)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.deps import Sessao, sessao, tenant
from app.container import TenantServices
from app.domain.notificacoes import NotificacaoInvalida

router = APIRouter(prefix="/v1")
Tenant = Annotated[TenantServices, Depends(tenant)]
Sess = Annotated[Sessao, Depends(sessao)]


class TokenEntrada(BaseModel):
    token: str = Field(max_length=200)
    plataforma: Literal["android", "ios"]


class NotificacaoSaida(BaseModel):
    id: str
    categoria: str
    titulo: str
    corpo: str
    criada_em: int
    lida: bool
    destino: str


class CentralSaida(BaseModel):
    itens: list[NotificacaoSaida]
    nao_lidas: int


class LidasEntrada(BaseModel):
    ids: list[str] | None = Field(default=None, max_length=100)
    todas: bool = False


@router.put("/push/token", status_code=204)
async def registrar_token(corpo: TokenEntrada, t: Tenant, s: Sess) -> None:
    try:
        await t.notificacoes.registrar_token(s.documento, s.familia, corpo.token, corpo.plataforma)
    except NotificacaoInvalida:
        raise HTTPException(422, detail={"codigo": "TOKEN_INVALIDO"}) from None


@router.delete("/push/token", status_code=204)
async def remover_token(t: Tenant, s: Sess) -> None:
    await t.notificacoes.remover_token(s.documento, s.familia)


@router.get("/notificacoes", response_model=CentralSaida)
async def central(t: Tenant, s: Sess) -> CentralSaida:
    itens, nao_lidas = await t.notificacoes.listar(s.documento)
    return CentralSaida(itens=[NotificacaoSaida(**asdict(i)) for i in itens], nao_lidas=nao_lidas)


@router.post("/notificacoes/lidas", status_code=204)
async def marcar_lidas(corpo: LidasEntrada, t: Tenant, s: Sess) -> None:
    if corpo.ids is None and not corpo.todas:
        raise HTTPException(422, detail={"codigo": "ENTRADA_INVALIDA"})
    await t.notificacoes.marcar_lidas(s.documento, None if corpo.todas else corpo.ids)


@router.get("/notificacoes/preferencias")
async def preferencias(t: Tenant, s: Sess) -> dict[str, bool]:
    return await t.notificacoes.preferencias(s.documento)


@router.put("/notificacoes/preferencias")
async def definir_preferencias(novas: dict[str, bool], t: Tenant, s: Sess) -> dict[str, bool]:
    try:
        await t.notificacoes.definir_preferencias(s.documento, novas)
    except NotificacaoInvalida:
        raise HTTPException(422, detail={"codigo": "PREFERENCIA_INVALIDA"}) from None
    return await t.notificacoes.preferencias(s.documento)
