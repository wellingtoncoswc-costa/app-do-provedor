"""T10 (RF-020, RF-021): notas fiscais e documentos do contrato pela API, sempre pelo contrato da sessão."""

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.services import auth as auth_mod
from tests.fakes import CPF_ATIVO, FakeErp

PROIBIDOS = ["cancelamento", "contratofidelidade", "termoprivacidade", "termoaceite_web", "qualquer"]


@pytest.fixture(autouse=True)
def _sem_limite_de_envios(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)


async def _entrar(c: httpx.AsyncClient, sender: DevOtpSender) -> dict[str, str]:
    r = await c.post("/v1/auth/iniciar", json={"documento": CPF_ATIVO})
    desafio = r.json()["desafio"]
    await c.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})
    assert sender.ultimo is not None
    r = await c.post(
        "/v1/auth/verificar", json={"desafio": desafio, "codigo": sender.ultimo[1], "dispositivo": "aparelho-0000"}
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_RF020_lista_notas_dos_ultimos_12_meses_sem_canceladas_e_o_catalogo(
    cliente: httpx.AsyncClient, sender: DevOtpSender
) -> None:
    h = await _entrar(cliente, sender)
    r = await cliente.get("/v1/contratos/1302/documentos", headers=h)
    assert r.status_code == 200
    j = r.json()
    assert [n["id"] for n in j["notas"]] == ["U-4512", "U-4391"]  # mais recente primeiro; sem a antiga nem a cancelada
    assert set(j["notas"][0]) == {"id", "numero", "serie", "emissao", "valor"}
    assert j["contrato"] == [
        {"tipo": "contrato", "titulo": "Contrato de prestação de serviço", "formato": "pdf"},
        {"tipo": "termoadesao", "titulo": "Termo de adesão", "formato": "texto"},
        {"tipo": "termocomodato", "titulo": "Termo de comodato", "formato": "pdf"},
    ]
    assert "link" not in r.text and "http" not in r.text  # o app nunca recebe URL


async def test_RF020_pdf_da_nota_com_cabecalhos_seguros(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender)
    r = await cliente.get("/v1/contratos/1302/notas/U-4512/pdf", headers=h)
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["cache-control"] == "private, no-store"
    assert r.headers["content-disposition"] == 'inline; filename="nota-fiscal.pdf"'


async def test_RF020_nota_inexistente_ou_malformada_e_404_e_malformada_nem_chega_ao_erp(
    cliente: httpx.AsyncClient, sender: DevOtpSender, erp: FakeErp
) -> None:
    h = await _entrar(cliente, sender)
    r = await cliente.get("/v1/contratos/1302/notas/U-9999/pdf", headers=h)
    assert (r.status_code, r.json()["detail"]["codigo"]) == (404, "DOCUMENTO_INDISPONIVEL")
    erp.docs_chamadas.clear()
    for ruim in ("abc", "U-", "U-1-2", "%2e%2e", "U-" + "9" * 30):
        r = await cliente.get(f"/v1/contratos/1302/notas/{ruim}/pdf", headers=h)
        assert (r.status_code, r.json()["detail"]["codigo"]) == (404, "DOCUMENTO_NAO_ENCONTRADO"), ruim
    assert erp.docs_chamadas == []


async def test_RF021_contrato_em_pdf_e_termo_em_texto(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender)
    r = await cliente.get("/v1/contratos/1302/documentos/contrato", headers=h)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF")
    assert r.headers["content-disposition"] == 'inline; filename="documento.pdf"'
    r = await cliente.get("/v1/contratos/1302/documentos/termoadesao", headers=h)
    assert r.status_code == 200
    assert r.headers["content-type"] == "text/plain; charset=utf-8"
    assert "content-disposition" not in r.headers
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "private, no-store"
    assert "Cláusula 1" in r.text


async def test_RF021_modelo_nao_cadastrado_e_404_indisponivel(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender)
    r = await cliente.get("/v1/contratos/1302/documentos/termocomodato", headers=h)
    assert (r.status_code, r.json()["detail"]["codigo"]) == (404, "DOCUMENTO_INDISPONIVEL")


@pytest.mark.parametrize("tipo", PROIBIDOS)
async def test_RN21_tipo_fora_da_lista_e_404_sem_chamar_o_erp(
    cliente: httpx.AsyncClient, sender: DevOtpSender, erp: FakeErp, tipo: str
) -> None:
    h = await _entrar(cliente, sender)
    erp.docs_chamadas.clear()
    r = await cliente.get(f"/v1/contratos/1302/documentos/{tipo}", headers=h)
    assert (r.status_code, r.json()["detail"]["codigo"]) == (404, "DOCUMENTO_NAO_ENCONTRADO")
    assert erp.docs_chamadas == []


async def test_RN09_contrato_de_outro_assinante_e_403_e_sem_sessao_e_401(
    cliente: httpx.AsyncClient, sender: DevOtpSender, erp: FakeErp
) -> None:
    h = await _entrar(cliente, sender)
    erp.docs_chamadas.clear()
    for caminho in ("documentos", "notas/U-4512/pdf", "documentos/contrato"):
        r = await cliente.get(f"/v1/contratos/5/{caminho}", headers=h)
        assert (r.status_code, r.json()["detail"]["codigo"]) == (403, "CONTRATO_NAO_PERMITIDO"), caminho
        assert (await cliente.get(f"/v1/contratos/1302/{caminho}")).status_code == 401, caminho
    assert erp.docs_chamadas == []


async def test_erp_fora_do_ar_e_503(cliente: httpx.AsyncClient, sender: DevOtpSender, erp: FakeErp) -> None:
    h = await _entrar(cliente, sender)
    erp.erp_fora = True
    for caminho in ("documentos", "notas/U-4512/pdf", "documentos/contrato"):
        r = await cliente.get(f"/v1/contratos/1302/{caminho}", headers=h)
        assert (r.status_code, r.json()["detail"]["codigo"]) == (503, "ERP_INDISPONIVEL"), caminho


async def test_limite_de_20_por_minuto_por_documento(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender)
    for _ in range(20):
        assert (await cliente.get("/v1/contratos/1302/documentos", headers=h)).status_code == 200
    r = await cliente.get("/v1/contratos/1302/documentos", headers=h)
    assert r.status_code == 429 and r.json()["detail"]["codigo"] == "LIMITE_DE_DOCUMENTOS"
    assert r.headers["retry-after"] == "60"


async def test_erros_nao_carregam_cpf_numero_nem_url(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender)
    corpos = [
        (await cliente.get("/v1/contratos/1302/notas/U-9999/pdf", headers=h)).text,
        (await cliente.get("/v1/contratos/1302/documentos/cancelamento", headers=h)).text,
        (await cliente.get("/v1/contratos/5/documentos", headers=h)).text,
    ]
    for corpo in corpos:
        assert CPF_ATIVO not in corpo and "9999" not in corpo and "http" not in corpo
