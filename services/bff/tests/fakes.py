from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.domain.models import (
    Cliente,
    CobrancaPix,
    Contato,
    Contrato,
    Fatura,
    SituacaoContrato,
    SituacaoFatura,
    StatusConexao,
    TipoContato,
)

CPF_ATIVO = "52998224725"
CPF_SO_CANCELADO = "11144477735"
CNPJ = "11222333000181"


def fatura(fid: int, situacao: SituacaoFatura, venc: date, pago: date | None = None) -> Fatura:
    return Fatura(fid, situacao, Decimal("99.90"), Decimal("99.90"), venc, pago, "0049...", None)


class FakeErp:
    def __init__(self) -> None:
        self.clientes = {
            CPF_ATIVO: Cliente(
                CPF_ATIVO,
                "MARIA SOUZA",
                (
                    Contrato(1302, SituacaoContrato.ATIVO, "Fibra 500 Mega"),
                    Contrato(1877, SituacaoContrato.SUSPENSO, "Fibra Empresa 300"),
                    Contrato(900, SituacaoContrato.CANCELADO, "Antigo"),
                ),
                (
                    Contato(TipoContato.CELULAR, "(73) 99999-1234"),
                    Contato(TipoContato.EMAIL, "maria@exemplo.com"),
                ),
            ),
            CPF_SO_CANCELADO: Cliente(
                CPF_SO_CANCELADO,
                "JOAO",
                (Contrato(77, SituacaoContrato.CANCELADO, "Antigo"),),
                (Contato(TipoContato.CELULAR, "(73) 98888-0000"),),
            ),
        }
        self.faturas = {
            1302: [
                fatura(1, SituacaoFatura.ABERTA, date(2027, 1, 10)),
                fatura(2, SituacaoFatura.PAGA, date(2026, 12, 10), date(2026, 12, 8)),
                fatura(3, SituacaoFatura.PAGA, date(2026, 5, 10), date(2026, 5, 9)),
            ]
        }
        self.pix_chamadas: list[tuple[int, int]] = []

    async def buscar_cliente(self, documento: str) -> Cliente | None:
        return self.clientes.get(documento)

    async def listar_faturas(self, contrato_id: int) -> list[Fatura]:
        return list(self.faturas.get(contrato_id, []))

    async def gerar_pix(self, contrato_id: int, fatura_id: int) -> CobrancaPix:
        self.pix_chamadas.append((contrato_id, fatura_id))
        return CobrancaPix(fatura_id, "00020126...PIX")

    async def status_conexao(self, contrato_id: int) -> StatusConexao:
        return StatusConexao(True, "Serviço Online")
