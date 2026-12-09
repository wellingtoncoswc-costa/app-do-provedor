"""RN-06 (máx. 5 aparelhos por documento) e revogação imediata (RF-008)."""

import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.store.memory import MemoryStore
from app.services import auth as auth_mod
from app.services.auth import AuthService, SessaoInvalida, Tokens
from tests.fakes import CPF_ATIVO, FakeErp


@pytest.fixture(autouse=True)
def _sem_limite_de_envios(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)  # os testes fazem vários logins no mesmo documento


@pytest.fixture
def sender() -> DevOtpSender:
    return DevOtpSender()


@pytest.fixture
def auth(sender: DevOtpSender) -> AuthService:
    return AuthService("t", "App", FakeErp(), MemoryStore(), sender, "s" * 40, 900, 3600)


async def _login(auth: AuthService, sender: DevOtpSender, aparelho: str, nome: str = "Aparelho") -> Tokens:
    desafio, _ = await auth.iniciar(CPF_ATIVO)
    await auth.enviar_codigo(desafio, 0)
    assert sender.ultimo is not None
    tokens, _ = await auth.verificar(desafio, sender.ultimo[1], aparelho, nome)
    return tokens


async def test_RN06_sexto_login_revoga_o_mais_antigo(auth: AuthService, sender: DevOtpSender) -> None:
    primeiro = await _login(auth, sender, "aparelho-0000")
    for i in range(1, 5):
        await _login(auth, sender, f"aparelho-000{i}")
    assert len(await auth.aparelhos(CPF_ATIVO)) == 5
    ultimo = await _login(auth, sender, "aparelho-0005")
    nomes = [a.dispositivo for a in await auth.aparelhos(CPF_ATIVO)]
    assert len(nomes) == 5 and "aparelho-0000" not in nomes and "aparelho-0005" in nomes
    with pytest.raises(SessaoInvalida):
        await auth.renovar(primeiro.refresh_token, "aparelho-0000")
    assert (await auth.renovar(ultimo.refresh_token, "aparelho-0005")).access_token


async def test_RN06_mesmo_aparelho_nao_ocupa_nova_vaga(auth: AuthService, sender: DevOtpSender) -> None:
    antigo = await _login(auth, sender, "aparelho-0000", "Pixel antigo")
    novo = await _login(auth, sender, "aparelho-0000", "Pixel novo")
    lista = await auth.aparelhos(CPF_ATIVO)
    assert len(lista) == 1 and lista[0].nome == "Pixel novo"
    with pytest.raises(SessaoInvalida):
        await auth.renovar(antigo.refresh_token, "aparelho-0000")
    assert (await auth.renovar(novo.refresh_token, "aparelho-0000")).access_token


async def test_RN06_renovar_mantem_a_vaga_e_atualiza_ultimo_uso(auth: AuthService, sender: DevOtpSender) -> None:
    t = await _login(auth, sender, "aparelho-0000")
    antes = (await auth.aparelhos(CPF_ATIVO))[0]
    await auth.renovar(t.refresh_token, "aparelho-0000")
    depois = await auth.aparelhos(CPF_ATIVO)
    assert len(depois) == 1 and depois[0].familia == antes.familia
    assert depois[0].ultimo_uso >= antes.ultimo_uso


async def test_RF008_revogar_encerra_a_sessao_do_aparelho(auth: AuthService, sender: DevOtpSender) -> None:
    t = await _login(auth, sender, "aparelho-0000")
    familia = (await auth.aparelhos(CPF_ATIVO))[0].familia
    assert await auth.revogar(CPF_ATIVO, familia) is True
    assert await auth.aparelhos(CPF_ATIVO) == []
    with pytest.raises(SessaoInvalida):
        await auth.renovar(t.refresh_token, "aparelho-0000")
    assert await auth.familia_ativa(familia) is False


async def test_RF008_revogar_familia_de_outro_documento_nao_faz_nada(auth: AuthService, sender: DevOtpSender) -> None:
    await _login(auth, sender, "aparelho-0000")
    familia = (await auth.aparelhos(CPF_ATIVO))[0].familia
    assert await auth.revogar("11144477735", familia) is False
    assert await auth.familia_ativa(familia) is True


async def test_nome_do_aparelho_e_limpo_e_limitado(auth: AuthService, sender: DevOtpSender) -> None:
    await _login(auth, sender, "aparelho-0000", "  " + "x" * 200 + "\n\t")
    nome = (await auth.aparelhos(CPF_ATIVO))[0].nome
    assert len(nome) == 60 and nome == nome.strip()
    await _login(auth, sender, "aparelho-0001", "   ")
    assert (await auth.aparelhos(CPF_ATIVO))[1].nome == "Aparelho"
