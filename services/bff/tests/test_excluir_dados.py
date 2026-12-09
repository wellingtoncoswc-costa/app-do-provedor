"""RF-009 / RN-31: exclusão dos dados do app. Apaga de verdade (nada de CPF sobrando) e não afeta o contrato."""

import json
import logging

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.store.memory import MemoryStore
from app.services import auth as auth_mod
from app.services.auth import AuthService, SessaoInvalida
from tests.fakes import CPF_ATIVO, FakeErp

OUTRO = "11144477735"


@pytest.fixture(autouse=True)
def _sem_limite_de_envios(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)


@pytest.fixture
def store() -> MemoryStore:
    return MemoryStore()


@pytest.fixture
def sender() -> DevOtpSender:
    return DevOtpSender()


@pytest.fixture
def auth(store: MemoryStore, sender: DevOtpSender) -> AuthService:
    return AuthService("t", "App", FakeErp(), store, sender, "s" * 40, 900, 3600)


async def _login(auth: AuthService, sender: DevOtpSender, aparelho: str):
    desafio, _ = await auth.iniciar(CPF_ATIVO)
    await auth.enviar_codigo(desafio, 0)
    assert sender.ultimo is not None
    tokens, _ = await auth.verificar(desafio, sender.ultimo[1], aparelho, "Pixel")
    return tokens


def _dados(store: MemoryStore) -> str:
    return json.dumps({k: v[0] for k, v in store._dados.items()})


async def test_RN31_exclusao_revoga_todos_os_aparelhos_e_apaga_o_registro(
    auth: AuthService, sender: DevOtpSender
) -> None:
    a = await _login(auth, sender, "aparelho-0000")
    b = await _login(auth, sender, "aparelho-0001")
    assert await auth.excluir_dados(CPF_ATIVO) == 2
    assert await auth.aparelhos(CPF_ATIVO) == []
    for t, dev in ((a, "aparelho-0000"), (b, "aparelho-0001")):
        with pytest.raises(SessaoInvalida):
            await auth.renovar(t.refresh_token, dev)
    fam = auth.decodificar(a.access_token)["fam"]
    assert await auth.familia_ativa(str(fam)) is False  # o access token também morre na hora


async def test_RN31_nenhum_cpf_sobra_no_redis_depois_da_exclusao(
    auth: AuthService, sender: DevOtpSender, store: MemoryStore
) -> None:
    await _login(auth, sender, "aparelho-0000")
    await _login(auth, sender, "aparelho-0001")
    assert CPF_ATIVO in _dados(store)  # antes: o CPF está lá (registro de aparelhos e dos refresh tokens)
    await auth.excluir_dados(CPF_ATIVO)
    # O desafio de login (10 min) expira sozinho e fica fora desta conta; o que importa são os dados de sessão.
    restos = [k for k, v in store._dados.items() if CPF_ATIVO in v[0] and ":desafio:" not in k]
    assert restos == []


async def test_revogar_um_aparelho_tambem_apaga_o_refresh_dele(
    auth: AuthService, sender: DevOtpSender, store: MemoryStore
) -> None:
    t = await _login(auth, sender, "aparelho-0000")
    fam = (await auth.aparelhos(CPF_ATIVO))[0].familia
    refresh_antes = [k for k in store._dados if ":refresh:" in k]
    assert len(refresh_antes) == 1
    assert await auth.revogar(CPF_ATIVO, fam) is True
    assert [
        k for k in store._dados if ":refresh:" in k
    ] == []  # antes só era marcado como revogado: o CPF ficava 90 dias
    with pytest.raises(SessaoInvalida):
        await auth.renovar(t.refresh_token, "aparelho-0000")


async def test_sexto_login_ao_expulsar_o_mais_antigo_tambem_apaga_o_refresh_dele(
    auth: AuthService, sender: DevOtpSender, store: MemoryStore
) -> None:
    for i in range(6):
        await _login(auth, sender, f"aparelho-000{i}")
    assert len([k for k in store._dados if ":refresh:" in k]) == 5


async def test_renovar_mantem_um_unico_refresh_por_aparelho(
    auth: AuthService, sender: DevOtpSender, store: MemoryStore
) -> None:
    t = await _login(auth, sender, "aparelho-0000")
    t2 = await auth.renovar(t.refresh_token, "aparelho-0000")
    await auth.renovar(t2.refresh_token, "aparelho-0000")
    assert len([k for k in store._dados if ":refresh:" in k]) == 1
    await auth.excluir_dados(CPF_ATIVO)
    assert [k for k in store._dados if ":refresh:" in k] == []


async def test_exclusao_nao_apaga_os_bloqueios_de_seguranca(
    auth: AuthService, sender: DevOtpSender, store: MemoryStore
) -> None:
    """Excluir os dados não pode servir para escapar do bloqueio do OTP (RN-01)."""
    await _login(auth, sender, "aparelho-0000")
    await store.set(auth._k("bloqueio", CPF_ATIVO), "1", 900)
    await auth.excluir_dados(CPF_ATIVO)
    assert await store.get(auth._k("bloqueio", CPF_ATIVO)) == "1"


async def test_exclusao_so_afeta_o_proprio_documento(
    auth: AuthService, sender: DevOtpSender, store: MemoryStore
) -> None:
    await _login(auth, sender, "aparelho-0000")
    cliente = await FakeErp().buscar_cliente(CPF_ATIVO)
    assert cliente is not None
    await auth._registrar_aparelho(OUTRO, "aparelho-9999", "Outro", "fam-do-outro")
    await auth.excluir_dados(CPF_ATIVO)
    assert [a.familia for a in await auth.aparelhos(OUTRO)] == ["fam-do-outro"]
    assert await auth.familia_ativa("fam-do-outro") is True


async def test_exclusao_sem_aparelhos_e_ok_e_o_assinante_pode_voltar(auth: AuthService, sender: DevOtpSender) -> None:
    assert await auth.excluir_dados(CPF_ATIVO) == 0
    t = await _login(auth, sender, "aparelho-0000")
    assert t.access_token and len(await auth.aparelhos(CPF_ATIVO)) == 1


# ----------------------------------------------------------------------------- API
from app.config import Settings, TenantConfig  # noqa: E402
from app.container import Container  # noqa: E402
from app.main import criar_app  # noqa: E402

TENANTS = {"vips-fibra": TenantConfig("vips-fibra", "Vip's", "https://sgp.invalid", "app", "tok")}
H = {"X-Tenant": "vips-fibra"}


async def _cliente_api(sender: DevOtpSender, erp: FakeErp | None = None) -> httpx.AsyncClient:
    settings = Settings(jwt_secret="x" * 40, redis_url=None, sentry_dsn=None)  # type: ignore[call-arg]
    c = Container.montar(settings, TENANTS, store=MemoryStore(), sender=sender, erps={"vips-fibra": erp or FakeErp()})
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=criar_app(c)), base_url="http://bff", headers=H)


async def _entrar(c: httpx.AsyncClient, sender: DevOtpSender, aparelho: str = "aparelho-0000") -> dict[str, str]:
    desafio = (await c.post("/v1/auth/iniciar", json={"documento": CPF_ATIVO})).json()["desafio"]
    await c.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})
    assert sender.ultimo is not None
    r = await c.post(
        "/v1/auth/verificar", json={"desafio": desafio, "codigo": sender.ultimo[1], "dispositivo": aparelho}
    )
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


async def test_api_exclusao_devolve_204_e_a_sessao_morre_na_hora(sender: DevOtpSender) -> None:
    async with await _cliente_api(sender) as c:
        h = await _entrar(c, sender)
        assert (await c.get("/v1/contratos", headers=h)).status_code == 200
        r = await c.delete("/v1/conta/dados", headers=h)
        assert r.status_code == 204 and r.content == b""
        assert (await c.get("/v1/contratos", headers=h)).status_code == 401
        assert (await c.get("/v1/conta/aparelhos", headers=h)).status_code == 401


async def test_api_exclusao_exige_sessao(sender: DevOtpSender) -> None:
    async with await _cliente_api(sender) as c:
        assert (await c.delete("/v1/conta/dados")).status_code == 401
        assert (await c.delete("/v1/conta/dados", headers={"Authorization": "Bearer lixo"})).status_code == 401


async def test_api_exclusao_nao_toca_no_sgp_nem_no_contrato(sender: DevOtpSender) -> None:
    erp = FakeErp()
    async with await _cliente_api(sender, erp) as c:
        h = await _entrar(c, sender)
        antes = (await erp.buscar_cliente(CPF_ATIVO)).contratos  # type: ignore[union-attr]
        await c.delete("/v1/conta/dados", headers=h)
        assert (await erp.buscar_cliente(CPF_ATIVO)).contratos == antes  # type: ignore[union-attr]
        h2 = await _entrar(c, sender, "aparelho-0001")  # o assinante volta a entrar normalmente
        assert (await c.get("/v1/contratos", headers=h2)).status_code == 200


async def test_api_exclusao_registra_o_pedido_sem_cpf_no_log(
    sender: DevOtpSender, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    async with await _cliente_api(sender) as c:
        h = await _entrar(c, sender)
        await c.delete("/v1/conta/dados", headers=h)
    linhas = [r.getMessage() for r in caplog.records if "exclus" in r.getMessage().lower()]
    assert len(linhas) == 1 and CPF_ATIVO not in caplog.text and "vips-fibra" in linhas[0]
