from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import Sessao, contrato_autorizado, sessao, tenant
from app.api.schemas import (
    AparelhoSaida,
    ConexaoSaida,
    ContratoSaida,
    EnviarCodigoEntrada,
    FaturaSaida,
    IniciarEntrada,
    IniciarSaida,
    PixSaida,
    RenovarEntrada,
    SessaoSaida,
    TokensSaida,
    VerificarEntrada,
)
from app.container import TenantServices
from app.domain.documento import DocumentoInvalido
from app.domain.models import Contrato
from app.ports.erp import ErpIndisponivel
from app.ports.otp import CanalNaoSuportado, OtpIndisponivel
from app.services.auth import AuthErro
from app.services.faturas import FaturaNaoEncontrada

router = APIRouter(prefix="/v1")
Tenant = Annotated[TenantServices, Depends(tenant)]


def _erro_auth(exc: AuthErro) -> HTTPException:
    headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
    return HTTPException(exc.status, detail={"codigo": exc.codigo}, headers=headers)


def _ip(request: Request) -> str:
    header = request.app.state.container.ip_header
    if header and (valor := request.headers.get(header, "").split(",")[0].strip()):
        return valor
    return request.client.host if request.client else "desconhecido"


def _erp_fora() -> HTTPException:
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail={"codigo": "ERP_INDISPONIVEL"})


def _contrato(c: Contrato) -> ContratoSaida:
    return ContratoSaida(id=c.id, situacao=c.situacao.value, plano=c.plano, endereco=c.endereco)


@router.post("/auth/iniciar", response_model=IniciarSaida)
async def iniciar(entrada: IniciarEntrada, t: Tenant, request: Request) -> IniciarSaida:
    try:
        await t.auth.limitar_ip("iniciar", _ip(request), t.auth.limite_ip_iniciar)
        desafio, contatos = await t.auth.iniciar(entrada.documento)
    except AuthErro as exc:
        raise _erro_auth(exc) from exc
    except DocumentoInvalido as exc:
        raise HTTPException(422, detail={"codigo": "DOCUMENTO_INVALIDO"}) from exc
    except ErpIndisponivel as exc:
        raise _erp_fora() from exc
    return IniciarSaida(desafio=desafio, contatos=[c.__dict__ for c in contatos])


@router.post("/auth/enviar-codigo", status_code=204)
async def enviar_codigo(entrada: EnviarCodigoEntrada, t: Tenant, request: Request) -> None:
    try:
        await t.auth.limitar_ip("enviar", _ip(request), t.auth.limite_ip_enviar)
        await t.auth.enviar_codigo(entrada.desafio, entrada.contato_id)
    except AuthErro as exc:
        raise _erro_auth(exc) from exc
    except CanalNaoSuportado as exc:
        raise HTTPException(422, detail={"codigo": "CANAL_NAO_SUPORTADO"}) from exc
    except OtpIndisponivel as exc:
        raise HTTPException(502, detail={"codigo": "OTP_INDISPONIVEL"}) from exc


@router.post("/auth/verificar", response_model=SessaoSaida)
async def verificar(entrada: VerificarEntrada, t: Tenant) -> SessaoSaida:
    try:
        tokens, cliente = await t.auth.verificar(
            entrada.desafio, entrada.codigo, entrada.dispositivo, entrada.nome_dispositivo
        )
    except AuthErro as exc:
        raise _erro_auth(exc) from exc
    except ErpIndisponivel as exc:
        raise _erp_fora() from exc
    return SessaoSaida(
        **tokens.__dict__,
        nome=cliente.nome,
        contratos=[_contrato(c) for c in cliente.contratos if c.acessivel],
    )


@router.post("/auth/renovar", response_model=TokensSaida)
async def renovar(entrada: RenovarEntrada, t: Tenant) -> TokensSaida:
    try:
        tokens = await t.auth.renovar(entrada.refresh_token, entrada.dispositivo)
    except AuthErro as exc:
        raise _erro_auth(exc) from exc
    except ErpIndisponivel as exc:
        raise _erp_fora() from exc
    return TokensSaida(**tokens.__dict__)


@router.get("/conta/aparelhos", response_model=list[AparelhoSaida])
async def listar_aparelhos(t: Tenant, s: Annotated[Sessao, Depends(sessao)]) -> list[AparelhoSaida]:
    return [
        AparelhoSaida(
            id=a.familia, nome=a.nome, criado_em=a.criado_em, ultimo_uso=a.ultimo_uso, atual=a.familia == s.familia
        )
        for a in await t.auth.aparelhos(s.documento)
    ]


@router.delete("/conta/aparelhos/{aparelho_id}", status_code=204)
async def revogar_aparelho(aparelho_id: str, t: Tenant, s: Annotated[Sessao, Depends(sessao)]) -> None:
    if not await t.auth.revogar(s.documento, aparelho_id):
        raise HTTPException(404, detail={"codigo": "APARELHO_NAO_ENCONTRADO"})


@router.delete("/conta/dados", status_code=204)
async def excluir_dados(t: Tenant, s: Annotated[Sessao, Depends(sessao)]) -> None:
    """RF-009 / RN-31: o assinante apaga os dados do app (sessões e aparelhos) e é deslogado. Não afeta o contrato."""
    await t.auth.excluir_dados(s.documento)


@router.get("/contratos", response_model=list[ContratoSaida])
async def contratos(t: Tenant, s: Annotated[Sessao, Depends(sessao)]) -> list[ContratoSaida]:
    try:
        cliente = await t.erp.buscar_cliente(s.documento)
    except ErpIndisponivel as exc:
        raise _erp_fora() from exc
    if cliente is None:
        return []
    return [_contrato(c) for c in cliente.contratos if c.acessivel and c.id in s.contratos]


@router.get("/contratos/{contrato_id}/faturas", response_model=list[FaturaSaida])
async def faturas(
    t: Tenant,
    contrato_id: Annotated[int, Depends(contrato_autorizado)],
    situacao: Literal["abertas", "pagas"] = "abertas",
) -> list[FaturaSaida]:
    try:
        lista = await (t.faturas.abertas(contrato_id) if situacao == "abertas" else t.faturas.pagas(contrato_id))
    except ErpIndisponivel as exc:
        raise _erp_fora() from exc
    return [FaturaSaida(**{**f.__dict__, "situacao": f.situacao.value}) for f in lista]


@router.post("/contratos/{contrato_id}/faturas/{fatura_id}/pix", response_model=PixSaida)
async def pix(t: Tenant, contrato_id: Annotated[int, Depends(contrato_autorizado)], fatura_id: int) -> PixSaida:
    try:
        cobranca = await t.faturas.pix(contrato_id, fatura_id)
    except FaturaNaoEncontrada as exc:
        raise HTTPException(404, detail={"codigo": "FATURA_NAO_ENCONTRADA"}) from exc
    except ErpIndisponivel as exc:
        raise _erp_fora() from exc
    return PixSaida(**cobranca.__dict__)


@router.get("/contratos/{contrato_id}/conexao", response_model=ConexaoSaida)
async def conexao(t: Tenant, contrato_id: Annotated[int, Depends(contrato_autorizado)]) -> ConexaoSaida:
    try:
        st = await t.erp.status_conexao(contrato_id)
    except ErpIndisponivel as exc:
        raise _erp_fora() from exc
    return ConexaoSaida(online=st.online, mensagem=st.mensagem)
