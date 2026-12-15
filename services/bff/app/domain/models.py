"""Modelos de domínio, independentes do ERP (ver docs/04-arquitetura.md §5)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum


class SituacaoContrato(StrEnum):
    ATIVO = "ativo"
    SUSPENSO = "suspenso"
    CANCELADO = "cancelado"
    OUTRO = "outro"


class TipoContato(StrEnum):
    WHATSAPP = "whatsapp"
    CELULAR = "celular"
    EMAIL = "email"


class SituacaoFatura(StrEnum):
    ABERTA = "aberta"
    PAGA = "paga"
    CANCELADA = "cancelada"


@dataclass(frozen=True)
class Contato:
    tipo: TipoContato
    valor: str

    def mascarado(self) -> str:
        if self.tipo is TipoContato.EMAIL:
            usuario, _, dominio = self.valor.partition("@")
            return f"{usuario[:1]}•••••@{dominio}"
        digitos = "".join(c for c in self.valor if c.isdigit())
        return f"••••-{digitos[-4:]}"


@dataclass(frozen=True)
class Contrato:
    id: int
    situacao: SituacaoContrato
    plano: str
    endereco: str | None = None
    vencimento_dia: int | None = None

    @property
    def acessivel(self) -> bool:
        """RN-03: ativo e suspenso entram no app; cancelado não."""
        return self.situacao in (SituacaoContrato.ATIVO, SituacaoContrato.SUSPENSO)


@dataclass(frozen=True)
class Cliente:
    documento: str
    nome: str
    contratos: tuple[Contrato, ...]
    contatos: tuple[Contato, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class Fatura:
    id: int
    situacao: SituacaoFatura
    valor: Decimal
    valor_atualizado: Decimal
    vencimento: date
    pago_em: date | None
    linha_digitavel: str | None
    pdf_url: str | None


@dataclass(frozen=True)
class CobrancaPix:
    fatura_id: int
    copia_e_cola: str
    qrcode_imagem: str | None = None


@dataclass(frozen=True)
class StatusConexao:
    online: bool
    mensagem: str


@dataclass(frozen=True)
class OrdemServico:
    """Visita técnica agendada e ainda não encerrada (só o necessário para o aviso)."""

    id: int
    agendada_para: date
    hora: str | None  # "HH:MM", quando o SGP informa
