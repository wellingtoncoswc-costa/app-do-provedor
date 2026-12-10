from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class IniciarEntrada(BaseModel):
    documento: str = Field(examples=["123.456.789-09"])


class ContatoSaida(BaseModel):
    id: int
    tipo: str
    mascarado: str


class IniciarSaida(BaseModel):
    desafio: str
    contatos: list[ContatoSaida]


class EnviarCodigoEntrada(BaseModel):
    desafio: str
    contato_id: int


class VerificarEntrada(BaseModel):
    desafio: str
    codigo: str = Field(pattern=r"^\d{6}$")
    dispositivo: str = Field(min_length=8, max_length=128)
    nome_dispositivo: str = Field(default="Aparelho", max_length=200)


class RenovarEntrada(BaseModel):
    refresh_token: str
    dispositivo: str = Field(min_length=8, max_length=128)


class TokensSaida(BaseModel):
    access_token: str
    refresh_token: str
    expira_em: int


class AparelhoSaida(BaseModel):
    id: str
    nome: str
    criado_em: int
    ultimo_uso: int
    atual: bool


class ContratoSaida(BaseModel):
    id: int
    situacao: str
    plano: str
    endereco: str | None


class SessaoSaida(TokensSaida):
    nome: str
    contratos: list[ContratoSaida]


class FaturaSaida(BaseModel):
    id: int
    situacao: str
    valor: Decimal
    valor_atualizado: Decimal
    vencimento: date
    pago_em: date | None
    linha_digitavel: str | None
    pdf_url: str | None


class NotaSaida(BaseModel):
    id: str
    numero: int
    serie: str
    emissao: date
    valor: Decimal


class DocumentoContratoSaida(BaseModel):
    tipo: str
    titulo: str
    formato: str


class DocumentosSaida(BaseModel):
    notas: list[NotaSaida]
    contrato: list[DocumentoContratoSaida]


class PixSaida(BaseModel):
    fatura_id: int
    copia_e_cola: str
    qrcode_imagem: str | None


class ConexaoSaida(BaseModel):
    online: bool
    mensagem: str
