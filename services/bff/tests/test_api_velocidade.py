"""Rotas do histórico de velocidade (T8)."""

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.services import auth as auth_mod
from tests.test_api_aparelhos import _entrar

CORPO = {"download_mbps": 480.5, "upload_mbps": 240.1, "latencia_ms": 8.2, "jitter_ms": 1.1}


@pytest.fixture(autouse=True)
def _sem_limite_de_envios(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)


async def test_exige_sessao(cliente: httpx.AsyncClient) -> None:
    assert (await cliente.get("/v1/contratos/1302/velocidade")).status_code == 401
    assert (await cliente.post("/v1/contratos/1302/velocidade", json=CORPO)).status_code == 401


async def test_registra_e_lista(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    r = await cliente.post("/v1/contratos/1302/velocidade", json=CORPO, headers=h)
    assert r.status_code == 201 and r.json()["download_mbps"] == 480.5
    lista = (await cliente.get("/v1/contratos/1302/velocidade", headers=h)).json()
    assert len(lista) == 1
    assert set(lista[0]) == {
        "id",
        "em",
        "download_mbps",
        "upload_mbps",
        "latencia_ms",
        "jitter_ms",
        "comodo",
        "sinal_dbm",
        "banda_ghz",
    }
    assert lista[0]["comodo"] is None


async def test_contrato_de_outro_assinante_403(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    assert (await cliente.post("/v1/contratos/77/velocidade", json=CORPO, headers=h)).status_code == 403
    assert (await cliente.get("/v1/contratos/77/velocidade", headers=h)).status_code == 403


@pytest.mark.parametrize(
    ("campo", "valor"),
    [("download_mbps", 0), ("download_mbps", -5), ("upload_mbps", 10_001), ("latencia_ms", -1), ("jitter_ms", 20_000)],
)
async def test_valores_fora_do_limite_422(
    cliente: httpx.AsyncClient, sender: DevOtpSender, campo: str, valor: float
) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    r = await cliente.post("/v1/contratos/1302/velocidade", json={**CORPO, campo: valor}, headers=h)
    assert r.status_code == 422


async def test_limite_por_hora_429(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    for _ in range(10):
        assert (await cliente.post("/v1/contratos/1302/velocidade", json=CORPO, headers=h)).status_code == 201
    r = await cliente.post("/v1/contratos/1302/velocidade", json=CORPO, headers=h)
    assert r.status_code == 429 and r.json()["detail"]["codigo"] == "LIMITE_DE_TESTES"


async def test_excluir_dados_apaga_o_historico(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    await cliente.post("/v1/contratos/1302/velocidade", json=CORPO, headers=h)
    assert (await cliente.delete("/v1/conta/dados", headers=h)).status_code == 204
    h2 = await _entrar(cliente, sender, "aparelho-0002")
    assert (await cliente.get("/v1/contratos/1302/velocidade", headers=h2)).json() == []


async def test_registra_comodo_sinal_e_banda(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    corpo = {**CORPO, "comodo": "Quarto", "sinal_dbm": -67, "banda_ghz": 2.4}
    r = await cliente.post("/v1/contratos/1302/velocidade", json=corpo, headers=h)
    assert r.status_code == 201
    assert (r.json()["comodo"], r.json()["sinal_dbm"], r.json()["banda_ghz"]) == ("Quarto", -67, 2.4)


@pytest.mark.parametrize(
    ("campo", "valor"),
    [("sinal_dbm", 5), ("sinal_dbm", -101), ("banda_ghz", 6.0), ("banda_ghz", 3), ("comodo", "x" * 41)],
)
async def test_extras_fora_do_limite_422(
    cliente: httpx.AsyncClient, sender: DevOtpSender, campo: str, valor: float | str
) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    r = await cliente.post("/v1/contratos/1302/velocidade", json={**CORPO, campo: valor}, headers=h)
    assert r.status_code == 422


async def test_banda_5_inteiro_e_aceita(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    h = await _entrar(cliente, sender, "aparelho-0001")
    r = await cliente.post("/v1/contratos/1302/velocidade", json={**CORPO, "banda_ghz": 5}, headers=h)
    assert r.status_code == 201 and r.json()["banda_ghz"] == 5.0
