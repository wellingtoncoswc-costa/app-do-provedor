"""T12: API administrativa interna (AbbyChat -> BFF). Consultar e revogar aparelhos de um assinante, sempre pelo
documento informado, com chave própria e perfil revalidado a cada ação."""

import logging
from collections.abc import AsyncIterator

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.store.memory import MemoryStore
from app.config import Settings, TenantConfig
from app.container import Container
from app.main import criar_app
from app.services import auth as auth_mod
from tests.conftest import SEGREDO
from tests.fakes import CPF_ATIVO, CPF_SO_CANCELADO, FakeErp

CHAVE = "k" * 40
ADMIN = {"X-Admin-Key": CHAVE, "X-Admin-User": "7", "X-Admin-Role": "admin"}
SUPERVISOR = {**ADMIN, "X-Admin-Role": "supervisor"}


@pytest.fixture(autouse=True)
def _sem_limite_de_envios(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)


def _app(admin_key: str | None) -> httpx.AsyncClient:
    sender = DevOtpSender()
    settings = Settings(jwt_secret=SEGREDO, admin_key=admin_key, redis_url=None)
    tenants = {"vips-fibra": TenantConfig("vips-fibra", "Vip's Fibra Cliente", "https://sgp.invalid", "app", "tok")}
    container = Container.montar(settings, tenants, store=MemoryStore(), sender=sender, erps={"vips-fibra": FakeErp()})
    c = httpx.AsyncClient(transport=httpx.ASGITransport(app=criar_app(container)), base_url="http://bff")
    c.sender = sender  # type: ignore[attr-defined]
    return c


@pytest.fixture
async def c() -> AsyncIterator[httpx.AsyncClient]:
    async with _app(CHAVE) as cli:
        yield cli


async def _entrar(c: httpx.AsyncClient, aparelho: str, nome: str) -> dict[str, str]:
    h = {"X-Tenant": "vips-fibra"}
    r = await c.post("/v1/auth/iniciar", json={"documento": CPF_ATIVO}, headers=h)
    desafio = r.json()["desafio"]
    await c.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0}, headers=h)
    codigo = c.sender.ultimo[1]  # type: ignore[attr-defined]
    r = await c.post(
        "/v1/auth/verificar",
        json={"desafio": desafio, "codigo": codigo, "dispositivo": aparelho, "nome_dispositivo": nome},
        headers=h,
    )
    assert r.status_code == 200, r.text
    return {"X-Tenant": "vips-fibra", "Authorization": f"Bearer {r.json()['access_token']}"}


async def _consultar(c: httpx.AsyncClient, doc: str = CPF_ATIVO, h: dict[str, str] = ADMIN) -> httpx.Response:
    return await c.post("/internal/admin/aparelhos/consultar", json={"cpfcnpj": doc}, headers=h)


async def test_sem_chave_configurada_a_rota_nao_existe() -> None:
    async with _app(None) as cli:
        assert (await _consultar(cli)).status_code == 404


async def test_chave_errada_ou_ausente_e_401(c: httpx.AsyncClient) -> None:
    assert (await _consultar(c, h={**ADMIN, "X-Admin-Key": "x" * 40})).status_code == 401
    sem = {k: v for k, v in ADMIN.items() if k != "X-Admin-Key"}
    assert (await _consultar(c, h=sem)).status_code == 401


@pytest.mark.parametrize("perfil", [None, "", "agent", "developer", "ADMIN", "root"])
async def test_perfil_fora_de_admin_ou_supervisor_e_403(c: httpx.AsyncClient, perfil: str | None) -> None:
    h = {k: v for k, v in ADMIN.items() if k != "X-Admin-Role"}
    if perfil is not None:
        h["X-Admin-Role"] = perfil
    assert (await _consultar(c, h=h)).status_code == 403


async def test_sem_usuario_e_403(c: httpx.AsyncClient) -> None:
    h = {k: v for k, v in ADMIN.items() if k != "X-Admin-User"}
    assert (await _consultar(c, h=h)).status_code == 403


async def test_consultar_lista_so_os_campos_permitidos_do_documento(c: httpx.AsyncClient) -> None:
    await _entrar(c, "aparelho-0000", "Pixel 7")
    await _entrar(c, "aparelho-0001", "iPhone")
    for h in (ADMIN, SUPERVISOR):
        r = await _consultar(c, h=h)
        assert r.status_code == 200
        itens = r.json()["aparelhos"]
        assert [i["nome"] for i in itens] == ["Pixel 7", "iPhone"]
        assert all(set(i) == {"id", "nome", "criado_em", "ultimo_uso"} for i in itens)
        assert len({i["id"] for i in itens}) == 2
        assert CPF_ATIVO not in r.text and "fam" not in r.text and "Bearer" not in r.text
    assert (await _consultar(c, CPF_SO_CANCELADO)).json() == {"aparelhos": []}


async def test_entrada_invalida_e_422(c: httpx.AsyncClient) -> None:
    assert (await _consultar(c, "123")).status_code == 422
    r = await c.post(
        "/internal/admin/aparelhos/consultar", json={"cpfcnpj": CPF_ATIVO, "tenant": "nao-existe"}, headers=ADMIN
    )
    assert r.status_code == 422


async def _revogar(
    c: httpx.AsyncClient, aparelho_id: str | None, doc: str = CPF_ATIVO, h: dict[str, str] = ADMIN
) -> httpx.Response:
    return await c.post(
        "/internal/admin/aparelhos/revogar", json={"cpfcnpj": doc, "aparelho_id": aparelho_id}, headers=h
    )


async def test_revogar_um_aparelho_vale_na_hora_e_so_dele(c: httpx.AsyncClient) -> None:
    a = await _entrar(c, "aparelho-0000", "Pixel 7")
    b = await _entrar(c, "aparelho-0001", "iPhone")
    alvo = (await _consultar(c)).json()["aparelhos"][0]["id"]
    r = await _revogar(c, alvo)
    assert (r.status_code, r.json()) == (200, {"revogados": 1})
    assert (await c.get("/v1/contratos", headers=a)).status_code == 401  # o access token ainda não expirou
    assert (await c.get("/v1/contratos", headers=b)).status_code == 200
    assert [i["nome"] for i in (await _consultar(c)).json()["aparelhos"]] == ["iPhone"]


async def test_revogar_todos_derruba_todas_as_sessoes(c: httpx.AsyncClient) -> None:
    a = await _entrar(c, "aparelho-0000", "Pixel 7")
    b = await _entrar(c, "aparelho-0001", "iPhone")
    r = await _revogar(c, None)
    assert (r.status_code, r.json()) == (200, {"revogados": 2})
    for h in (a, b):
        assert (await c.get("/v1/contratos", headers=h)).status_code == 401
    assert (await _consultar(c)).json() == {"aparelhos": []}


async def test_so_admin_revoga(c: httpx.AsyncClient) -> None:
    a = await _entrar(c, "aparelho-0000", "Pixel 7")
    alvo = (await _consultar(c)).json()["aparelhos"][0]["id"]
    assert (await _revogar(c, alvo, h=SUPERVISOR)).status_code == 403
    assert (await _revogar(c, None, h=SUPERVISOR)).status_code == 403
    assert (await c.get("/v1/contratos", headers=a)).status_code == 200  # nada foi revogado


async def test_id_de_outro_documento_ou_inventado_e_404_e_nao_revoga_nada(c: httpx.AsyncClient) -> None:
    a = await _entrar(c, "aparelho-0000", "Pixel 7")
    alvo = (await _consultar(c)).json()["aparelhos"][0]["id"]
    assert (await _revogar(c, alvo, doc=CPF_SO_CANCELADO)).status_code == 404  # id real, documento errado
    assert (await _revogar(c, "0" * 24)).status_code == 404
    assert (await _revogar(c, "../../x")).status_code == 404
    assert (await c.get("/v1/contratos", headers=a)).status_code == 200


async def test_revogar_sem_aparelhos_devolve_zero(c: httpx.AsyncClient) -> None:
    r = await _revogar(c, None, doc=CPF_SO_CANCELADO)
    assert (r.status_code, r.json()) == (200, {"revogados": 0})


async def test_cpf_nunca_aparece_em_log_nem_em_erro(c: httpx.AsyncClient, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    await _entrar(c, "aparelho-0000", "Pixel 7")
    textos = [(await _consultar(c)).text, (await _revogar(c, None)).text, (await _revogar(c, "x" * 24)).text]
    textos.append((await _consultar(c, h={**ADMIN, "X-Admin-Key": "errada"})).text)
    assert CPF_ATIVO not in "".join(textos) + caplog.text
    assert "admin_acao" in caplog.text  # o evento existe, sem o documento
