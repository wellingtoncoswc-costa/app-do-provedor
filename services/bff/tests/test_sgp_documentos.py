"""T10: notas fiscais e documentos do contrato no SGP. Todas as respostas são fictícias."""

import logging
from datetime import date
from decimal import Decimal

import httpx
import pytest
import respx

from app.adapters.sgp.client import SgpClient
from app.adapters.sgp.html_texto import html_para_texto
from app.domain.documentos import FORMATOS
from app.observabilidade import configurar_logs
from app.ports.erp import DocumentoIndisponivel, ErpIndisponivel

BASE = "https://sgp.exemplo"
PDF = b"%PDF-1.4\n" + b"0" * 64
LINK = f"{BASE}/spublic/notafiscal/aaaa1111-bbbb-2222-cccc-333344445555"


def _nota(**extra: object) -> dict[str, object]:
    return {
        "numero": 4512,
        "serie": "U",
        "modelo": "21",
        "status": 2,
        "valortotal": 99.9,
        "data_emissao": "2026-12-03 10:15:00",
        "data_cancela": "None",  # o SGP devolve o TEXTO "None" quando não foi cancelada
        "link": LINK,
        "empresa_razao_social": "NAO DEVE VAZAR",
        **extra,
    }


@pytest.fixture
def sgp() -> SgpClient:
    return SgpClient(BASE, "app", "tok")


@respx.mock
async def test_RF020_lista_notas_no_formato_real(sgp: SgpClient) -> None:
    respx.post(f"{BASE}/api/central/notafiscal/list/").mock(return_value=httpx.Response(200, json=[_nota()]))
    [n] = await sgp.listar_notas(1302)
    assert (n.id, n.numero, n.serie, n.emissao, n.valor, n.cancelada) == (
        "U-4512",
        4512,
        "U",
        date(2026, 12, 3),
        Decimal("99.9"),
        False,
    )
    assert "link" not in repr(n) and "NAO DEVE" not in repr(n)


@respx.mock
async def test_RF020_data_cancela_texto_none_nao_e_cancelada_mas_data_real_e(sgp: SgpClient) -> None:
    corpo = [_nota(numero=1), _nota(numero=2, data_cancela="2026-12-04 09:00:00"), _nota(numero=3, data_cancela="")]
    respx.post(f"{BASE}/api/central/notafiscal/list/").mock(return_value=httpx.Response(200, json=corpo))
    assert [n.cancelada for n in await sgp.listar_notas(1)] == [False, True, False]


@respx.mock
async def test_RF020_lista_vazia_e_nota_sem_data_ignorada(sgp: SgpClient) -> None:
    rota = respx.post(f"{BASE}/api/central/notafiscal/list/")
    rota.mock(return_value=httpx.Response(200, json=[]))
    assert await sgp.listar_notas(1) == []
    rota.mock(return_value=httpx.Response(200, json=[_nota(data_emissao=None)]))
    assert await sgp.listar_notas(1) == []


@respx.mock
async def test_RF020_baixa_o_pdf_pelo_link_da_nota(sgp: SgpClient) -> None:
    respx.post(f"{BASE}/api/central/notafiscal/list/").mock(return_value=httpx.Response(200, json=[_nota()]))
    respx.get(LINK).mock(return_value=httpx.Response(200, content=PDF, headers={"content-type": "application/pdf"}))
    assert await sgp.baixar_nota(1302, "U-4512") == PDF


@respx.mock
async def test_RF020_nota_inexistente_ou_id_malformado(sgp: SgpClient) -> None:
    respx.post(f"{BASE}/api/central/notafiscal/list/").mock(return_value=httpx.Response(200, json=[_nota()]))
    for ruim in ("U-9999", "X-4512", "../x", ""):
        with pytest.raises(DocumentoIndisponivel):
            await sgp.baixar_nota(1302, ruim)


@pytest.mark.parametrize(
    "link",
    [
        "https://evil.exemplo/spublic/notafiscal/aaaa",  # outro host
        "http://sgp.exemplo/spublic/notafiscal/aaaa",  # sem TLS
        "https://sgp.exemplo/api/central/titulos/",  # caminho fora do permitido
        "https://sgp.exemplo/spublic/notafiscal/../../admin",  # truque de caminho
        "https://sgp.exemplo@evil.exemplo/spublic/notafiscal/aaaa",  # userinfo
        "https://sgp.exemplo:8443/spublic/notafiscal/aaaa",  # outra porta
        "file:///etc/passwd",
        "",
        None,
    ],
)
@respx.mock
async def test_RF020_link_fora_da_regra_nunca_e_buscado(sgp: SgpClient, link: str | None) -> None:
    respx.post(f"{BASE}/api/central/notafiscal/list/").mock(return_value=httpx.Response(200, json=[_nota(link=link)]))
    qualquer = respx.route().mock(return_value=httpx.Response(200, content=PDF))
    qualquer.reset()  # só conta as chamadas a partir daqui (a de listagem já foi registrada acima)
    with pytest.raises(DocumentoIndisponivel):
        await sgp.baixar_nota(1302, "U-4512")
    assert not any(c.request.url.host != "sgp.exemplo" or c.request.method == "GET" for c in respx.calls)


@respx.mock
async def test_RF020_redirecionamento_nao_e_seguido(sgp: SgpClient) -> None:
    respx.post(f"{BASE}/api/central/notafiscal/list/").mock(return_value=httpx.Response(200, json=[_nota()]))
    respx.get(LINK).mock(return_value=httpx.Response(302, headers={"location": "https://evil.exemplo/x"}))
    alvo = respx.get("https://evil.exemplo/x").mock(return_value=httpx.Response(200, content=PDF))
    with pytest.raises(DocumentoIndisponivel):
        await sgp.baixar_nota(1302, "U-4512")
    assert not alvo.called


@respx.mock
async def test_RF020_conteudo_que_nao_e_pdf_ou_e_grande_demais_e_recusado(sgp: SgpClient) -> None:
    respx.post(f"{BASE}/api/central/notafiscal/list/").mock(return_value=httpx.Response(200, json=[_nota()]))
    rota = respx.get(LINK)
    rota.mock(return_value=httpx.Response(200, content=b"<html>login</html>"))
    with pytest.raises(DocumentoIndisponivel):
        await sgp.baixar_nota(1302, "U-4512")
    rota.mock(return_value=httpx.Response(200, content=b"%PDF" + b"0" * (10 * 1024 * 1024)))
    with pytest.raises(DocumentoIndisponivel):
        await sgp.baixar_nota(1302, "U-4512")
    rota.mock(return_value=httpx.Response(404))
    with pytest.raises(DocumentoIndisponivel):
        await sgp.baixar_nota(1302, "U-4512")


@respx.mock
async def test_RF020_sgp_fora_do_ar_e_erro_de_erp(sgp: SgpClient) -> None:
    respx.post(f"{BASE}/api/central/notafiscal/list/").mock(return_value=httpx.Response(200, json=[_nota()]))
    respx.get(LINK).mock(side_effect=httpx.ConnectError("x"))
    with pytest.raises(ErpIndisponivel):
        await sgp.baixar_nota(1302, "U-4512")


@respx.mock
async def test_RF021_contrato_pdf_vai_no_corpo_do_formulario_mesmo_sendo_get(sgp: SgpClient) -> None:
    rota = respx.get(f"{BASE}/api/contratos/print/contrato").mock(return_value=httpx.Response(200, content=PDF))
    d = await sgp.documento_contrato(1302, "contrato")
    assert (d.conteudo, d.formato) == (PDF, "pdf")
    corpo = rota.calls.last.request.content.decode()
    assert "contrato=1302" in corpo and "app=app" in corpo and "token=tok" in corpo
    assert "contrato=1302" not in str(rota.calls.last.request.url)  # na query o SGP responde 404


HTML_ADESAO = (
    "<html><head><style>.x{color:red}</style><script>alert('xss')</script></head><body>"
    "<h1>TERMO DE ADESÃO</h1><p>Cláusula 1 &ndash; o assinante declara estar ciente.</p>"
    "<table><tr><td>Plano</td><td>Fibra 500</td></tr></table>"
    "<a href='javascript:evil()' onclick='x()'>link</a></body></html>"
)


@respx.mock
async def test_RF021_termo_de_adesao_pdf_do_sgp_vai_como_pdf(sgp: SgpClient) -> None:
    """Regressão: o SGP da Vips devolve PDF no termo; ele era declarado "texto" e o app exibia os bytes como letras."""
    respx.get(f"{BASE}/api/contratos/print/termoadesao").mock(
        return_value=httpx.Response(200, content=b"%PDF-1.6\n...", headers={"content-type": "application/pdf"})
    )
    d = await sgp.documento_contrato(1302, "termoadesao")
    assert d.formato == "pdf" and d.conteudo.startswith(b"%PDF") and FORMATOS["termoadesao"] == "pdf"


@respx.mock
async def test_RF021_tipo_texto_converte_html_sem_script(sgp: SgpClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(FORMATOS, "termoadesao", "texto")  # nenhum tipo é "texto" hoje; a conversão continua coberta
    respx.get(f"{BASE}/api/contratos/print/termoadesao").mock(return_value=httpx.Response(200, text=HTML_ADESAO))
    d = await sgp.documento_contrato(1302, "termoadesao")
    texto = d.conteudo.decode()
    assert d.formato == "texto"
    assert "TERMO DE ADESÃO" in texto and "Cláusula 1 – o assinante declara" in texto and "Fibra 500" in texto
    for proibido in ("<", ">", "alert", "xss", "color:red", "javascript", "onclick", "evil"):
        assert proibido not in texto


@respx.mock
async def test_RF021_documento_nao_cadastrado_vira_indisponivel(sgp: SgpClient) -> None:
    vazio = "<html><script>window.print()</script></html>"  # é o que o SGP devolve quando não há modelo
    respx.get(f"{BASE}/api/contratos/print/termoadesao").mock(return_value=httpx.Response(200, text=vazio))
    respx.get(f"{BASE}/api/contratos/print/termocomodato").mock(return_value=httpx.Response(200, text=vazio))
    for tipo in ("termoadesao", "termocomodato"):
        with pytest.raises(DocumentoIndisponivel):
            await sgp.documento_contrato(1302, tipo)


@respx.mock
async def test_RF021_pdf_que_nao_e_pdf_e_pdf_grande_demais_sao_recusados(sgp: SgpClient) -> None:
    rota = respx.get(f"{BASE}/api/contratos/print/contrato")
    rota.mock(return_value=httpx.Response(200, content=b"MZ\x90\x00" + b"0" * 64))
    with pytest.raises(DocumentoIndisponivel):
        await sgp.documento_contrato(1302, "contrato")
    rota.mock(return_value=httpx.Response(200, content=b"%PDF" + b"0" * (10 * 1024 * 1024)))
    with pytest.raises(DocumentoIndisponivel):
        await sgp.documento_contrato(1302, "contrato")


@pytest.mark.parametrize(
    "tipo", ["cancelamento", "contratofidelidade", "termoprivacidade", "termoaceite_web", "x/../y", ""]
)
async def test_RF021_tipo_fora_da_lista_nem_chega_ao_sgp(sgp: SgpClient, tipo: str) -> None:
    with respx.mock(assert_all_called=False) as r:
        with pytest.raises(ValueError):
            await sgp.documento_contrato(1302, tipo)
        assert not r.calls


@respx.mock
async def test_RF021_erro_do_sgp_e_erro_de_erp(sgp: SgpClient) -> None:
    respx.get(f"{BASE}/api/contratos/print/contrato").mock(return_value=httpx.Response(500))
    with pytest.raises(ErpIndisponivel):
        await sgp.documento_contrato(1302, "contrato")


@respx.mock
async def test_documentos_nada_sensivel_vai_para_o_log(
    sgp: SgpClient, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    # O httpx registra a URL completa de cada chamada, e a URL do PDF da nota é pública e secreta. Quem a cala em
    # produção é `configurar_logs`; o teste usa essa configuração real (e restaura o estado global no fim).
    raiz = logging.getLogger()
    antes = (
        raiz.level,
        list(raiz.handlers),
        logging.getLogger("httpx").level,
        logging.getLogger("uvicorn.access").disabled,
    )
    configurar_logs("INFO")
    raiz.addHandler(caplog.handler)  # configurar_logs troca os handlers; sem isto o caplog ficaria vazio
    try:
        assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING
        await _baixa_nota_que_da_404(sgp)
        assert "notafiscal/list" not in caplog.text  # prova de que o caplog está vivo: nada de httpx, nem a rota
    finally:
        raiz.setLevel(antes[0])
        raiz.handlers[:] = antes[1]
        logging.getLogger("httpx").setLevel(antes[2])
        logging.getLogger("uvicorn.access").disabled = antes[3]
    tudo = caplog.text
    for segredo in ("4512", "aaaa1111", "99.9", "spublic", "NAO DEVE"):
        assert segredo not in tudo


@respx.mock
async def _baixa_nota_que_da_404(sgp: SgpClient) -> None:
    respx.post(f"{BASE}/api/central/notafiscal/list/").mock(return_value=httpx.Response(200, json=[_nota()]))
    respx.get(LINK).mock(return_value=httpx.Response(404))
    with pytest.raises(DocumentoIndisponivel):
        await sgp.baixar_nota(1302, "U-4512")


def test_html_para_texto_basico() -> None:
    assert html_para_texto("<p>a</p><p>b&amp;c</p>") == "a\n\nb&c"
    assert html_para_texto("<script>x()</script><style>y{}</style>só texto") == "só texto"
    assert html_para_texto("") == ""


def test_html_para_texto_quebra_do_codigo_fonte_vira_espaco_mas_pre_preserva() -> None:
    assert html_para_texto("<p>linha um\n   linha dois</p>") == "linha um linha dois"
    assert html_para_texto("<pre>campo: a\ncampo: b</pre>") == "campo: a\ncampo: b"
