from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal

from app.domain.documentos import DocumentoBaixado, NotaFiscal
from app.domain.models import (
    Cliente,
    CobrancaPix,
    Contato,
    Contrato,
    Fatura,
    OrdemServico,
    SituacaoContrato,
    SituacaoFatura,
    StatusConexao,
    TipoContato,
)
from app.ports.erp import DocumentoIndisponivel, ErpIndisponivel  # noqa: E402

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
        self.ordens: dict[int, list[OrdemServico]] = {}
        self.pix_chamadas: list[tuple[int, int]] = []
        hoje = date.today()
        self.notas = {
            1302: [
                NotaFiscal("U-4391", 4391, "U", hoje - timedelta(days=40), Decimal("99.90"), False),
                NotaFiscal("U-4512", 4512, "U", hoje - timedelta(days=8), Decimal("99.90"), False),
                NotaFiscal("U-4000", 4000, "U", hoje - timedelta(days=400), Decimal("89.90"), False),  # > 12 meses
                NotaFiscal("U-4200", 4200, "U", hoje - timedelta(days=120), Decimal("99.90"), True),  # cancelada
            ]
        }
        self.docs_chamadas: list[tuple[str, int, str]] = []
        self.erp_fora = False

    async def buscar_cliente(self, documento: str) -> Cliente | None:
        return self.clientes.get(documento)

    async def listar_faturas(self, contrato_id: int) -> list[Fatura]:
        return list(self.faturas.get(contrato_id, []))

    async def gerar_pix(self, contrato_id: int, fatura_id: int) -> CobrancaPix:
        self.pix_chamadas.append((contrato_id, fatura_id))
        return CobrancaPix(fatura_id, "00020126...PIX")

    async def status_conexao(self, contrato_id: int) -> StatusConexao:
        return StatusConexao(True, "Serviço Online")

    def _fora(self) -> None:
        if self.erp_fora:
            raise ErpIndisponivel("fora")

    async def listar_ordens_agendadas(self, contrato_id: int, a_partir_de: date) -> list[OrdemServico]:
        return self.ordens.get(contrato_id, [])

    async def listar_notas(self, contrato_id: int) -> list[NotaFiscal]:
        self.docs_chamadas.append(("listar", contrato_id, ""))
        self._fora()
        return list(self.notas.get(contrato_id, []))

    async def baixar_nota(self, contrato_id: int, nota_id: str) -> bytes:
        self.docs_chamadas.append(("nota", contrato_id, nota_id))
        self._fora()
        if nota_id not in {n.id for n in self.notas.get(contrato_id, [])}:
            raise DocumentoIndisponivel("x")
        return b"%PDF-1.4 nota ficticia"

    async def documento_contrato(self, contrato_id: int, tipo: str) -> DocumentoBaixado:
        self.docs_chamadas.append(("contrato", contrato_id, tipo))
        self._fora()
        if tipo == "termocomodato":  # modelo não cadastrado
            raise DocumentoIndisponivel("x")
        if tipo == "termoadesao":
            return DocumentoBaixado("TERMO DE ADESÃO\nCláusula 1".encode(), "texto")
        return DocumentoBaixado(b"%PDF-1.4 contrato ficticio", "pdf")


from app.ports.push import MensagemPush, PushIndisponivel  # noqa: E402


class FakePush:
    def __init__(self) -> None:
        self.enviados: list[MensagemPush] = []
        self.invalidos: set[str] = set()
        self.fora = False

    async def enviar(self, mensagens: Sequence[MensagemPush]) -> list[str]:
        if self.fora:
            raise PushIndisponivel()
        self.enviados.extend(mensagens)
        return [m.token for m in mensagens if m.token in self.invalidos]
