"""RF-008: listar e revogar aparelhos pela API; a revogação vale na hora."""

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.services import auth as auth_mod
from tests.fakes import CPF_ATIVO


@pytest.fixture(autouse=True)
def _sem_limite_de_envios(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)


async def _entrar(c: httpx.AsyncClient, sender: DevOtpSender, aparelho: str, nome: str | None = None) -> dict[str, str]:
    r = await c.post("/v1/auth/iniciar", json={"documento": CPF_ATIVO})
    desafio = r.json()["desafio"]
    await c.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})
    assert sender.ultimo is not None
    corpo = {"desafio": desafio, "codigo": sender.ultimo[1], "dispositivo": aparelho}
    if nome is not None:
        corpo["nome_dispositivo"] = nome
    r = await c.post("/v1/auth/verificar", json=corpo)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_RF008_lista_aparelhos_e_marca_o_atual(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    a = await _entrar(cliente, sender, "aparelho-0000", "Pixel 7")
    b = await _entrar(cliente, sender, "aparelho-0001")
    r = await cliente.get("/v1/conta/aparelhos", headers=b)
    assert r.status_code == 200
    itens = r.json()
    assert [(i["nome"], i["atual"]) for i in itens] == [("Pixel 7", False), ("Aparelho", True)]
    assert set(itens[0]) == {"id", "nome", "criado_em", "ultimo_uso", "atual"}
    assert (await cliente.get("/v1/conta/aparelhos", headers=a)).json()[0]["atual"] is True


async def test_RF008_revogar_outro_aparelho_vale_na_hora(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    a = await _entrar(cliente, sender, "aparelho-0000")
    b = await _entrar(cliente, sender, "aparelho-0001")
    alvo = next(i["id"] for i in (await cliente.get("/v1/conta/aparelhos", headers=b)).json() if not i["atual"])
    assert (await cliente.delete(f"/v1/conta/aparelhos/{alvo}", headers=b)).status_code == 204
    assert (await cliente.get("/v1/contratos", headers=a)).status_code == 401  # access token ainda não expirou
    assert (await cliente.get("/v1/contratos", headers=b)).status_code == 200
    assert len((await cliente.get("/v1/conta/aparelhos", headers=b)).json()) == 1


async def test_RF008_revogar_o_atual_encerra_a_sessao(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    a = await _entrar(cliente, sender, "aparelho-0000")
    atual = (await cliente.get("/v1/conta/aparelhos", headers=a)).json()[0]["id"]
    assert (await cliente.delete(f"/v1/conta/aparelhos/{atual}", headers=a)).status_code == 204
    assert (await cliente.get("/v1/contratos", headers=a)).status_code == 401


async def test_RF008_aparelho_inexistente_404(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    a = await _entrar(cliente, sender, "aparelho-0000")
    r = await cliente.delete("/v1/conta/aparelhos/nao-existe", headers=a)
    assert r.status_code == 404 and r.json()["detail"]["codigo"] == "APARELHO_NAO_ENCONTRADO"


async def test_RF008_exige_sessao(cliente: httpx.AsyncClient) -> None:
    assert (await cliente.get("/v1/conta/aparelhos")).status_code == 401
    assert (await cliente.delete("/v1/conta/aparelhos/x")).status_code == 401


async def test_RN06_sexto_aparelho_pela_api_derruba_o_primeiro(
    cliente: httpx.AsyncClient, sender: DevOtpSender
) -> None:
    primeiro = await _entrar(cliente, sender, "aparelho-0000")
    for i in range(1, 6):
        ultimo = await _entrar(cliente, sender, f"aparelho-000{i}")
    assert (await cliente.get("/v1/contratos", headers=primeiro)).status_code == 401
    assert len((await cliente.get("/v1/conta/aparelhos", headers=ultimo)).json()) == 5
