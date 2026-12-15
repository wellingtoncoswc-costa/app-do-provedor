from datetime import date
from decimal import Decimal

import httpx
import pytest
import respx

from app.adapters.sgp.client import SgpClient, _situacao_contrato
from app.domain.models import SituacaoContrato, SituacaoFatura, TipoContato
from app.ports.erp import ErpIndisponivel

BASE = "https://sgp.exemplo"

CONSULTA = {
    "msg": "Contrato(s) Localizado(s)",
    "contratos": [
        {
            "contratoId": 1302,
            "contratoStatusDisplay": " Ativo ",
            "planointernet": "Fibra 500 Mega",
            "razaoSocial": "MARIA SOUZA",
            "telefones": [{"id": 1, "tipoContato": "celular", "contato": "(73) 99999-1234", "inscricoes": []}],
            "emails": [{"id": 2, "tipoContato": "email", "contato": "maria@exemplo.com", "inscricoes": []}],
            "endereco_logradouro": "Rua A",
            "endereco_numero": 120,
            "endereco_cidade": "Itabela",
            "contratoCentralSenha": "SEGREDO1",
            "servico_senha": "SEGREDO2",
            "servico_wifi_password": "SEGREDO3",
        },
        {
            "contratoId": 1877,
            "contratoStatusDisplay": " Suspenso ",
            "planointernet": "300",
            "telefones": [{"id": 1, "tipoContato": "celular", "contato": "(73) 99999-1234", "inscricoes": []}],
        },
        {"contratoId": 900, "contratoStatusDisplay": "Cancelado", "planointernet": "x"},
    ],
}


@pytest.fixture
def sgp() -> SgpClient:
    return SgpClient(BASE, "abby", "token-secreto", httpx.AsyncClient())


@respx.mock
async def test_buscar_cliente_mapeia_contratos_e_contatos(sgp: SgpClient) -> None:
    rota = respx.post(f"{BASE}/api/ura/consultacliente/").mock(return_value=httpx.Response(200, json=CONSULTA))
    cliente = await sgp.buscar_cliente("52998224725")
    assert cliente is not None
    corpo = rota.calls[0].request.content.decode()
    assert "cpfcnpj=529.982.247-25" in corpo and "token=token-secreto" in corpo
    assert [c.situacao for c in cliente.contratos] == [
        SituacaoContrato.ATIVO,
        SituacaoContrato.SUSPENSO,
        SituacaoContrato.CANCELADO,
    ]
    assert {c.tipo for c in cliente.contatos} == {TipoContato.CELULAR, TipoContato.EMAIL}
    assert len(cliente.contatos) == 2  # telefone repetido não duplica


@respx.mock
async def test_RN09_campos_sensiveis_do_sgp_nunca_chegam_ao_dominio(sgp: SgpClient) -> None:
    respx.post(f"{BASE}/api/ura/consultacliente/").mock(return_value=httpx.Response(200, json=CONSULTA))
    cliente = await sgp.buscar_cliente("52998224725")
    texto = repr(cliente)
    for segredo in ("SEGREDO1", "SEGREDO2", "SEGREDO3"):
        assert segredo not in texto


@respx.mock
async def test_cliente_inexistente(sgp: SgpClient) -> None:
    respx.post(f"{BASE}/api/ura/consultacliente/").mock(return_value=httpx.Response(200, json={"contratos": []}))
    assert await sgp.buscar_cliente("52998224725") is None


@respx.mock
async def test_listar_faturas(sgp: SgpClient) -> None:
    respx.post(f"{BASE}/api/central/titulos/").mock(
        return_value=httpx.Response(
            200,
            json={
                "faturas": [
                    {
                        "id": 63675,
                        "statusid": 1,
                        "valor": 100,
                        "valorcorrigido": 104.13,
                        "vencimento": "2027-01-10",
                        "data_pagamento": None,
                        "linhadigitavel": "0049 1",
                        "link": "/teste/boleto/63530-X/",
                    },
                    {
                        "id": 61749,
                        "statusid": 2,
                        "valor": 100,
                        "vencimento": "2026-12-10",
                        "data_pagamento": "2026-12-08",
                    },
                ]
            },
        )
    )
    faturas = await sgp.listar_faturas(1302)
    assert faturas[0].situacao is SituacaoFatura.ABERTA
    assert faturas[0].valor_atualizado == Decimal("104.13")
    assert faturas[0].pdf_url == f"{BASE}/teste/boleto/63530-X/"
    assert faturas[1].pago_em == date(2026, 12, 8)


@respx.mock
async def test_status_conexao(sgp: SgpClient) -> None:
    rota = respx.post(f"{BASE}/api/ura/verificaacesso/").mock(
        return_value=httpx.Response(200, json={"status": 0, "msg": "Serviço Offline"})
    )
    assert (await sgp.status_conexao(1302)).online is False
    assert b"status_all=1" in rota.calls.last.request.content
    rota.mock(return_value=httpx.Response(200, json={"status": 1, "msg": "Serviço Online"}))
    assert (await sgp.status_conexao(1302)).online is True


@respx.mock
async def test_pix_usa_a_rota_da_ura_e_le_o_codigo(sgp: SgpClient) -> None:
    rota = respx.post(f"{BASE}/api/ura/pagamento/pix/346318").mock(
        return_value=httpx.Response(200, json={"status": 1, "msg": "PIX gerado", "pix": "00020126-copia-e-cola"})
    )
    pix = await sgp.gerar_pix(6974, 346318)
    assert pix.copia_e_cola == "00020126-copia-e-cola" and pix.qrcode_imagem is None
    assert b"contrato=6974" in rota.calls.last.request.content


@respx.mock
async def test_erro_do_sgp_vira_erp_indisponivel(sgp: SgpClient) -> None:
    respx.post(f"{BASE}/api/central/titulos/").mock(return_value=httpx.Response(500))
    with pytest.raises(ErpIndisponivel):
        await sgp.listar_faturas(1)


@respx.mock
async def test_RF002_contato_sem_valor_e_ignorado(sgp: SgpClient) -> None:
    corpo = {
        "contratos": [
            {
                "contratoId": 1,
                "contratoStatusDisplay": "Ativo",
                "telefones": [{"id": 9, "contato": ""}, {"id": 8}],
                "emails": [],
            }
        ]
    }
    respx.post(f"{BASE}/api/ura/consultacliente/").mock(return_value=httpx.Response(200, json=corpo))
    cliente = await sgp.buscar_cliente("52998224725")
    assert cliente is not None and cliente.contatos == ()


@pytest.mark.parametrize(
    ("display", "esperado"),
    [
        ("Ativo", SituacaoContrato.ATIVO),  # observado no SGP real (contratoStatus=1)
        (" Suspenso ", SituacaoContrato.SUSPENSO),  # hipótese, ainda não observado
        ("Cancelado", SituacaoContrato.CANCELADO),  # hipótese, ainda não observado
        (None, SituacaoContrato.OUTRO),
        ("Qualquer coisa", SituacaoContrato.OUTRO),
    ],
)
def test_RF005_situacao_do_contrato(display: str | None, esperado: SituacaoContrato) -> None:
    assert _situacao_contrato(display) == esperado
