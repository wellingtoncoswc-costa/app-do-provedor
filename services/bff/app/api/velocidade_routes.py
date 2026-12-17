"""Histórico de testes de velocidade do contrato (T8, RF-034)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.api.deps import contrato_autorizado, tenant
from app.container import TenantServices
from app.services.velocidade import LimiteDeTestes

router = APIRouter(prefix="/v1")
Tenant = Annotated[TenantServices, Depends(tenant)]


class TesteEntrada(BaseModel):
    download_mbps: float = Field(gt=0, le=10_000)
    upload_mbps: float = Field(gt=0, le=10_000)
    latencia_ms: float = Field(ge=0, le=10_000)
    jitter_ms: float = Field(ge=0, le=10_000)
    comodo: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] | None = None
    sinal_dbm: int | None = Field(default=None, ge=-100, le=0)
    banda_ghz: float | None = None

    @field_validator("banda_ghz")
    @classmethod
    def _banda_conhecida(cls, v: float | None) -> float | None:
        if v is not None and v not in (2.4, 5.0):
            raise ValueError("banda_ghz deve ser 2.4 ou 5")
        return v


class TesteSaida(BaseModel):
    id: str
    em: int
    download_mbps: float
    upload_mbps: float
    latencia_ms: float
    jitter_ms: float
    comodo: str | None = None
    sinal_dbm: int | None = None
    banda_ghz: float | None = None


@router.post("/contratos/{contrato_id}/velocidade", response_model=TesteSaida, status_code=201)
async def registrar(
    corpo: TesteEntrada, t: Tenant, contrato_id: Annotated[int, Depends(contrato_autorizado)]
) -> TesteSaida:
    try:
        teste = await t.velocidade.registrar(
            contrato_id,
            download_mbps=corpo.download_mbps,
            upload_mbps=corpo.upload_mbps,
            latencia_ms=corpo.latencia_ms,
            jitter_ms=corpo.jitter_ms,
            comodo=corpo.comodo,
            sinal_dbm=corpo.sinal_dbm,
            banda_ghz=corpo.banda_ghz,
        )
    except LimiteDeTestes:
        raise HTTPException(429, detail={"codigo": "LIMITE_DE_TESTES"}, headers={"Retry-After": "3600"}) from None
    return TesteSaida(**asdict(teste))


@router.get("/contratos/{contrato_id}/velocidade", response_model=list[TesteSaida])
async def listar(t: Tenant, contrato_id: Annotated[int, Depends(contrato_autorizado)]) -> list[TesteSaida]:
    return [TesteSaida(**asdict(x)) for x in await t.velocidade.listar(contrato_id)]
