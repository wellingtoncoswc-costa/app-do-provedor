"""Fluxo de login e autorização pela API (RN-01, RN-03, RN-09, RN-71)."""

import httpx

from app.adapters.otp.dev_sender import DevOtpSender
from tests.fakes import CPF_ATIVO, CPF_SO_CANCELADO, FakeErp

DISP = "aparelho-teste-001"


async def _login(c: httpx.AsyncClient, sender: DevOtpSender, doc: str = CPF_ATIVO) -> dict:
    r = await c.post("/v1/auth/iniciar", json={"documento": doc})
    assert r.status_code == 200, r.text
    desafio = r.json()["desafio"]
    r = await c.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})
    assert r.status_code == 204
    assert sender.ultimo is not None
    codigo = sender.ultimo[1]
    r = await c.post("/v1/auth/verificar", json={"desafio": desafio, "codigo": codigo, "dispositivo": DISP})
    return {"status": r.status_code, "json": r.json(), "desafio": desafio}


async def test_iniciar_mostra_contatos_mascarados(cliente: httpx.AsyncClient) -> None:
    r = await cliente.post("/v1/auth/iniciar", json={"documento": "529.982.247-25"})
    contatos = r.json()["contatos"]
    assert [c["mascarado"] for c in contatos] == ["••••-1234", "m•••••@exemplo.com"]
    assert "99999" not in r.text


async def test_RN02_documento_invalido(cliente: httpx.AsyncClient) -> None:
    r = await cliente.post("/v1/auth/iniciar", json={"documento": "111.111.111-11"})
    assert r.status_code == 422


async def test_login_completo_devolve_so_contratos_acessiveis(cliente: httpx.AsyncClient, sender) -> None:
    res = await _login(cliente, sender)
    assert res["status"] == 200
    ids = [c["id"] for c in res["json"]["contratos"]]
    assert ids == [1302, 1877]  # RN-03: cancelado fica de fora


async def test_RN03_so_contratos_cancelados_nao_entra(cliente: httpx.AsyncClient, sender) -> None:
    res = await _login(cliente, sender, CPF_SO_CANCELADO)
    assert res["status"] == 403
    assert res["json"]["detail"]["codigo"] == "CONTRATOS_CANCELADOS"


async def test_RN01_codigo_errado_bloqueia_apos_5_tentativas(cliente: httpx.AsyncClient, sender) -> None:
    r = await cliente.post("/v1/auth/iniciar", json={"documento": CPF_ATIVO})
    desafio = r.json()["desafio"]
    await cliente.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})
    certo = sender.ultimo[1]
    errado = "000000" if certo != "000000" else "111111"
    for _ in range(5):
        r = await cliente.post("/v1/auth/verificar", json={"desafio": desafio, "codigo": errado, "dispositivo": DISP})
        assert r.status_code == 401
    r = await cliente.post("/v1/auth/verificar", json={"desafio": desafio, "codigo": certo, "dispositivo": DISP})
    assert r.status_code == 429  # bloqueado mesmo com o código certo


async def test_RN01_limite_de_envios(cliente: httpx.AsyncClient) -> None:
    r = await cliente.post("/v1/auth/iniciar", json={"documento": CPF_ATIVO})
    desafio = r.json()["desafio"]
    status = [
        (await cliente.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})).status_code
        for _ in range(4)
    ]
    assert status == [204, 204, 204, 429]


async def test_RN09_contrato_de_outro_cliente_e_negado(cliente: httpx.AsyncClient, sender) -> None:
    res = await _login(cliente, sender)
    h = {"Authorization": f"Bearer {res['json']['access_token']}"}
    assert (await cliente.get("/v1/contratos/1302/faturas", headers=h)).status_code == 200
    assert (await cliente.get("/v1/contratos/900/faturas", headers=h)).status_code == 403  # cancelado
    assert (await cliente.get("/v1/contratos/5555/faturas", headers=h)).status_code == 403  # de outra pessoa


async def test_RN71_token_nao_vale_em_outro_tenant(cliente: httpx.AsyncClient, sender) -> None:
    res = await _login(cliente, sender)
    h = {"Authorization": f"Bearer {res['json']['access_token']}", "X-Tenant": "outro"}
    r = await cliente.get("/v1/contratos", headers=h)
    assert r.status_code == 403
    assert r.json()["detail"]["codigo"] == "TENANT_INCORRETO"


async def test_sem_token_e_401(cliente: httpx.AsyncClient) -> None:
    assert (await cliente.get("/v1/contratos")).status_code == 401


async def test_refresh_rotativo_e_reuso_revoga_familia(cliente: httpx.AsyncClient, sender) -> None:
    res = await _login(cliente, sender)
    r1 = res["json"]["refresh_token"]
    r = await cliente.post("/v1/auth/renovar", json={"refresh_token": r1, "dispositivo": DISP})
    assert r.status_code == 200
    r2 = r.json()["refresh_token"]
    # reuso do token antigo: negado e derruba a família
    assert (await cliente.post("/v1/auth/renovar", json={"refresh_token": r1, "dispositivo": DISP})).status_code == 401
    assert (await cliente.post("/v1/auth/renovar", json={"refresh_token": r2, "dispositivo": DISP})).status_code == 401


async def test_refresh_preso_ao_aparelho(cliente: httpx.AsyncClient, sender) -> None:
    res = await _login(cliente, sender)
    r = await cliente.post(
        "/v1/auth/renovar",
        json={"refresh_token": res["json"]["refresh_token"], "dispositivo": "outro-aparelho"},
    )
    assert r.status_code == 401


async def test_faturas_pix_e_conexao(cliente: httpx.AsyncClient, sender, erp: FakeErp) -> None:
    res = await _login(cliente, sender)
    h = {"Authorization": f"Bearer {res['json']['access_token']}"}
    abertas = (await cliente.get("/v1/contratos/1302/faturas", headers=h)).json()
    assert [f["id"] for f in abertas] == [1]
    pix = await cliente.post("/v1/contratos/1302/faturas/1/pix", headers=h)
    assert pix.status_code == 200 and pix.json()["copia_e_cola"].startswith("000201")
    # Pix de fatura paga ou inexistente não é gerado
    assert (await cliente.post("/v1/contratos/1302/faturas/2/pix", headers=h)).status_code == 404
    assert erp.pix_chamadas == [(1302, 1)]
    conexao = (await cliente.get("/v1/contratos/1302/conexao", headers=h)).json()
    assert conexao["online"] is True
