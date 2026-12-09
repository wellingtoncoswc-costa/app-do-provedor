"""RN-02: CPF sem cadastro é indistinguível de cliente real pela forma da resposta e pelo comportamento."""

import re

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.services import auth as auth_mod
from tests.fakes import CPF_ATIVO

CPF_SEM_CADASTRO = "39053344705"
OUTRO_CPF_SEM_CADASTRO = "16899535009"
MASCARA = re.compile(r"^(••••-\d{4}|[a-z]•••••@[a-z.]+)$")


async def _iniciar(c: httpx.AsyncClient, doc: str) -> httpx.Response:
    return await c.post("/v1/auth/iniciar", json={"documento": doc})


async def test_RN02_cpf_sem_cadastro_devolve_contatos_estaveis(cliente: httpx.AsyncClient) -> None:
    a = (await _iniciar(cliente, CPF_SEM_CADASTRO)).json()["contatos"]
    b = (await _iniciar(cliente, CPF_SEM_CADASTRO)).json()["contatos"]
    assert a == b and 1 <= len(a) <= 2


async def test_RN02_contatos_falsos_variam_por_documento(cliente: httpx.AsyncClient) -> None:
    mascaras = {
        tuple(c["mascarado"] for c in (await _iniciar(cliente, d)).json()["contatos"])
        for d in (CPF_SEM_CADASTRO, OUTRO_CPF_SEM_CADASTRO)
    }
    assert len(mascaras) == 2


async def test_RN02_forma_da_resposta_e_igual_a_de_um_cliente_real(cliente: httpx.AsyncClient) -> None:
    real = await _iniciar(cliente, CPF_ATIVO)
    falso = await _iniciar(cliente, CPF_SEM_CADASTRO)
    assert real.status_code == falso.status_code == 200
    assert set(real.json()) == set(falso.json())
    for c in falso.json()["contatos"]:
        assert set(c) == {"id", "tipo", "mascarado"} and MASCARA.match(c["mascarado"])
    assert [c["id"] for c in falso.json()["contatos"]] == list(range(len(falso.json()["contatos"])))


async def test_RN02_cpf_sem_cadastro_nao_envia_codigo(cliente: httpx.AsyncClient, sender: DevOtpSender) -> None:
    desafio = (await _iniciar(cliente, CPF_SEM_CADASTRO)).json()["desafio"]
    r = await cliente.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})
    assert r.status_code == 204 and sender.ultimo is None


async def test_RN02_envio_fantasma_tambem_conta_no_limite(
    cliente: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 2)
    desafio = (await _iniciar(cliente, CPF_SEM_CADASTRO)).json()["desafio"]
    codigos = [
        (await cliente.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})).status_code
        for _ in range(3)
    ]
    assert codigos == [204, 204, 429]


async def _tentativas(c: httpx.AsyncClient, doc: str) -> list[int]:
    desafio = (await _iniciar(c, doc)).json()["desafio"]
    await c.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})
    corpo = {"desafio": desafio, "codigo": "000000", "dispositivo": "aparelho-0000"}
    return [(await c.post("/v1/auth/verificar", json=corpo)).status_code for _ in range(7)]


async def test_RN02_verificar_se_comporta_igual_para_real_e_sem_cadastro(cliente: httpx.AsyncClient) -> None:
    real = await _tentativas(cliente, CPF_ATIVO)
    falso = await _tentativas(cliente, CPF_SEM_CADASTRO)
    assert real == falso == [401] * 5 + [429] * 2


async def test_RN02_codigo_nunca_valida_para_cpf_sem_cadastro(cliente: httpx.AsyncClient) -> None:
    desafio = (await _iniciar(cliente, CPF_SEM_CADASTRO)).json()["desafio"]
    await cliente.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})
    for n in range(0, 1000, 7):
        r = await cliente.post(
            "/v1/auth/verificar", json={"desafio": desafio, "codigo": f"{n:06d}", "dispositivo": "aparelho-0000"}
        )
        assert r.status_code in (401, 429)
