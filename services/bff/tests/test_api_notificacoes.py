"""Rotas do app: token de push, central e preferências (T11)."""

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.container import Container
from app.services import auth as auth_mod
from tests.fakes import CPF_ATIVO, FakePush
from tests.test_api_aparelhos import _entrar

TOK = "ExponentPushToken[aaaaaaaaaaaaaaaaaaaaaa]"


@pytest.fixture(autouse=True)
def _sem_limite_de_envios(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)


async def test_rotas_exigem_sessao(cliente: httpx.AsyncClient) -> None:
    assert (await cliente.get("/v1/notificacoes")).status_code == 401
    assert (await cliente.put("/v1/push/token", json={"token": TOK, "plataforma": "ios"})).status_code == 401


async def test_registrar_token_e_receber_push(
    cliente: httpx.AsyncClient, sender: DevOtpSender, container: Container, push: FakePush
) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    r = await cliente.put("/v1/push/token", json={"token": TOK, "plataforma": "android"}, headers=h)
    assert r.status_code == 204
    await container.tenants["vips-fibra"].notificacoes.notificar(CPF_ATIVO, "financeiro", "Fatura", "Vence", "fatura")
    assert [m.token for m in push.enviados] == [TOK]


async def test_token_invalido_422(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    r = await cliente.put("/v1/push/token", json={"token": "lixo", "plataforma": "android"}, headers=h)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "TOKEN_INVALIDO"


async def test_logout_do_aparelho_remove_o_token(
    cliente: httpx.AsyncClient, sender: DevOtpSender, container: Container, push: FakePush
) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    await cliente.put("/v1/push/token", json={"token": TOK, "plataforma": "ios"}, headers=h)
    assert (await cliente.delete("/v1/push/token", headers=h)).status_code == 204
    await container.tenants["vips-fibra"].notificacoes.notificar(CPF_ATIVO, "financeiro", "T", "C", "fatura")
    assert push.enviados == []


async def test_aparelho_revogado_deixa_de_receber(
    cliente: httpx.AsyncClient, sender: DevOtpSender, container: Container, push: FakePush
) -> None:
    a = await _entrar(cliente, sender, "aparelho-0000")
    b = await _entrar(cliente, sender, "aparelho-0001")
    await cliente.put("/v1/push/token", json={"token": TOK, "plataforma": "ios"}, headers=a)
    outro_id = (await cliente.get("/v1/conta/aparelhos", headers=b)).json()[0]["id"]
    assert (await cliente.delete(f"/v1/conta/aparelhos/{outro_id}", headers=b)).status_code == 204
    await container.tenants["vips-fibra"].notificacoes.notificar(CPF_ATIVO, "financeiro", "T", "C", "fatura")
    assert push.enviados == []


async def test_central_lista_marca_lidas(
    cliente: httpx.AsyncClient, sender: DevOtpSender, container: Container
) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    n = container.tenants["vips-fibra"].notificacoes
    a = await n.notificar(CPF_ATIVO, "financeiro", "A", "c", "fatura")
    await n.notificar(CPF_ATIVO, "chat", "B", "c", "suporte")
    r = await cliente.get("/v1/notificacoes", headers=h)
    assert r.json()["nao_lidas"] == 2 and [i["titulo"] for i in r.json()["itens"]] == ["B", "A"]
    assert set(r.json()["itens"][0]) == {"id", "categoria", "titulo", "corpo", "criada_em", "lida", "destino"}
    assert (await cliente.post("/v1/notificacoes/lidas", json={"ids": [a.id]}, headers=h)).status_code == 204
    assert (await cliente.get("/v1/notificacoes", headers=h)).json()["nao_lidas"] == 1
    assert (await cliente.post("/v1/notificacoes/lidas", json={"todas": True}, headers=h)).status_code == 204
    assert (await cliente.get("/v1/notificacoes", headers=h)).json()["nao_lidas"] == 0


async def test_marcar_lidas_sem_ids_nem_todas_422(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    assert (await cliente.post("/v1/notificacoes/lidas", json={}, headers=h)).status_code == 422


async def test_preferencias(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    padrao = {"avisos_gerais": True, "marketing": True}
    assert (await cliente.get("/v1/notificacoes/preferencias", headers=h)).json() == padrao
    r = await cliente.put("/v1/notificacoes/preferencias", json={"marketing": False}, headers=h)
    assert r.status_code == 200 and r.json() == {"avisos_gerais": True, "marketing": False}
    r = await cliente.put("/v1/notificacoes/preferencias", json={"financeiro": False}, headers=h)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "PREFERENCIA_INVALIDA"


async def test_central_e_so_do_proprio_documento(
    cliente: httpx.AsyncClient, sender: DevOtpSender, container: Container
) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    await container.tenants["vips-fibra"].notificacoes.notificar("11144477735", "financeiro", "alheia", "c", "fatura")
    assert (await cliente.get("/v1/notificacoes", headers=h)).json()["itens"] == []


async def test_excluir_dados_apaga_central_token_e_preferencias(
    cliente: httpx.AsyncClient, sender: DevOtpSender, container: Container
) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    n = container.tenants["vips-fibra"].notificacoes
    await cliente.put("/v1/push/token", json={"token": TOK, "plataforma": "ios"}, headers=h)
    await cliente.put("/v1/notificacoes/preferencias", json={"marketing": False}, headers=h)
    await n.notificar(CPF_ATIVO, "financeiro", "T", "c", "fatura")
    assert (await cliente.delete("/v1/conta/dados", headers=h)).status_code == 204
    assert await n.listar(CPF_ATIVO) == ([], 0)
    assert await n.documentos_com_push() == []
    assert await n.preferencias(CPF_ATIVO) == {"avisos_gerais": True, "marketing": True}
