"""Dependências HTTP: tenant, sessão e posse do contrato (RN-09, RN-71)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status

from app.container import Container, TenantServices
from app.services.auth import AuthErro


def container(request: Request) -> Container:
    c: Container = request.app.state.container
    return c


def tenant(
    x_tenant: Annotated[str, Header(alias="X-Tenant")],
    c: Annotated[Container, Depends(container)],
) -> TenantServices:
    servicos = c.tenants.get(x_tenant)
    if servicos is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"codigo": "TENANT_DESCONHECIDO"})
    return servicos


@dataclass(frozen=True)
class Sessao:
    documento: str
    contratos: tuple[int, ...]
    dispositivo: str
    familia: str
    tenant: str


async def sessao(
    t: Annotated[TenantServices, Depends(tenant)],
    authorization: Annotated[str | None, Header()] = None,
) -> Sessao:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail={"codigo": "SESSAO_INVALIDA"})
    try:
        dados = t.auth.decodificar(authorization[7:])
    except AuthErro as exc:
        raise HTTPException(exc.status, detail={"codigo": exc.codigo}) from exc
    if dados.get("ten") != t.config_id:  # RN-71: token de um tenant não vale em outro
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"codigo": "TENANT_INCORRETO"})
    familia = str(dados.get("fam", ""))
    if not familia or not await t.auth.familia_ativa(familia):  # RF-008: aparelho revogado perde o acesso na hora
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail={"codigo": "SESSAO_INVALIDA"})
    contratos = dados.get("ctr")
    assert isinstance(contratos, list)
    return Sessao(str(dados["sub"]), tuple(int(c) for c in contratos), str(dados.get("dev", "")), familia, t.config_id)


def contrato_autorizado(contrato_id: int, s: Annotated[Sessao, Depends(sessao)]) -> int:
    """RN-09: o contrato precisa pertencer ao documento autenticado."""
    if contrato_id not in s.contratos:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"codigo": "CONTRATO_NAO_PERMITIDO"})
    return contrato_id
