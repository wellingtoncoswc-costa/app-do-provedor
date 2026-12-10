"""API administrativa interna (T12, ADR-0005): só o AbbyChat chama, pela rede interna.

Fica em `/internal/admin/*` porque o Nginx público já devolve 404 para `/internal/`. A chave autentica o AbbyChat;
o usuário e o perfil vêm nos cabeçalhos e o BFF revalida a regra de cada ação (isto confia no AbbyChat inteiro:
um AbbyChat comprometido poderia forjar a identidade). O documento só vai no corpo, nunca em URL nem em log.
"""

from __future__ import annotations

import logging
import secrets
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

from app.container import Container, TenantServices
from app.services.auth import id_publico_aparelho
from app.services.chat import normalizar_documento

log = logging.getLogger(__name__)
router = APIRouter(prefix="/internal/admin", include_in_schema=False)

PERFIS_VER = frozenset({"admin", "supervisor"})
PERFIS_REVOGAR = frozenset({"admin"})


class Consulta(BaseModel):
    cpfcnpj: str
    tenant: str | None = None


class Revogacao(Consulta):
    aparelho_id: str | None = None  # None = todos


class AparelhoAdmin(BaseModel):
    id: str
    nome: str
    criado_em: int
    ultimo_uso: int


class AparelhosAdmin(BaseModel):
    aparelhos: list[AparelhoAdmin]


class Revogados(BaseModel):
    revogados: int


def _autorizar(
    request: Request, chave: str | None, usuario: str | None, perfil: str | None, permitidos: frozenset[str]
) -> Container:
    c: Container = request.app.state.container
    if not c.admin_key:
        raise HTTPException(404, detail={"codigo": "NAO_ENCONTRADO"})
    if not secrets.compare_digest((chave or "").encode(), c.admin_key.encode()):
        raise HTTPException(401, detail={"codigo": "CHAVE_INVALIDA"})
    if not (usuario or "").strip() or perfil not in permitidos:
        raise HTTPException(403, detail={"codigo": "PERFIL_NAO_PERMITIDO"})
    return c


def _alvo(c: Container, entrada: Consulta) -> tuple[TenantServices, str]:
    doc = normalizar_documento(entrada.cpfcnpj)
    tenant = entrada.tenant or (next(iter(c.tenants)) if len(c.tenants) == 1 else None)
    if doc is None or tenant not in c.tenants:
        raise HTTPException(422, detail={"codigo": "ENTRADA_INVALIDA"})
    return c.tenants[tenant], doc


@router.post("/aparelhos/consultar", response_model=AparelhosAdmin)
async def consultar(
    entrada: Consulta,
    request: Request,
    x_admin_key: Annotated[str | None, Header()] = None,
    x_admin_user: Annotated[str | None, Header()] = None,
    x_admin_role: Annotated[str | None, Header()] = None,
) -> AparelhosAdmin:
    c = _autorizar(request, x_admin_key, x_admin_user, x_admin_role, PERFIS_VER)
    t, doc = _alvo(c, entrada)
    lista = await t.auth.aparelhos(doc)
    log.info("admin_acao acao=consultar tenant=%s usuario=%s aparelhos=%d", t.config_id, x_admin_user, len(lista))
    return AparelhosAdmin(
        aparelhos=[
            AparelhoAdmin(
                id=id_publico_aparelho(a.familia), nome=a.nome, criado_em=a.criado_em, ultimo_uso=a.ultimo_uso
            )
            for a in lista
        ]
    )


@router.post("/aparelhos/revogar", response_model=Revogados)
async def revogar(
    entrada: Revogacao,
    request: Request,
    x_admin_key: Annotated[str | None, Header()] = None,
    x_admin_user: Annotated[str | None, Header()] = None,
    x_admin_role: Annotated[str | None, Header()] = None,
) -> Revogados:
    c = _autorizar(request, x_admin_key, x_admin_user, x_admin_role, PERFIS_REVOGAR)
    t, doc = _alvo(c, entrada)
    if entrada.aparelho_id is None:
        n = await t.auth.revogar_todos(doc)
    elif await t.auth.revogar_por_id_publico(doc, entrada.aparelho_id):
        n = 1
    else:
        raise HTTPException(404, detail={"codigo": "APARELHO_NAO_ENCONTRADO"})
    log.info("admin_acao acao=revogar tenant=%s usuario=%s revogados=%d", t.config_id, x_admin_user, n)
    return Revogados(revogados=n)
