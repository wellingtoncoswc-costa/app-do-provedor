"""Limites de tentativa por IP (anti-inundação, CGNAT-safe) e teto global de envios de OTP."""

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.store.memory import MemoryStore
from app.config import Settings, TenantConfig
from app.container import Container
from app.main import criar_app
from app.services import auth as auth_mod
from tests.fakes import CPF_ATIVO, FakeErp

CPF_FALSO = "39053344705"


def _cliente(**cfg: object) -> tuple[httpx.AsyncClient, MemoryStore]:
    store = MemoryStore()
    settings = Settings(jwt_secret="x" * 40, **cfg)  # type: ignore[arg-type]
    tenants = {"vips-fibra": TenantConfig("vips-fibra", "Vip's", "https://sgp.invalid", "app", "tok")}
    container = Container.montar(settings, tenants, store=store, sender=DevOtpSender(), erps={"vips-fibra": FakeErp()})
    transport = httpx.ASGITransport(app=criar_app(container))
    return httpx.AsyncClient(transport=transport, base_url="http://bff", headers={"X-Tenant": "vips-fibra"}), store


async def _iniciar(c: httpx.AsyncClient, doc: str = CPF_ATIVO, **headers: str) -> httpx.Response:
    return await c.post("/v1/auth/iniciar", json={"documento": doc}, headers=headers)


async def _enviar(c: httpx.AsyncClient, desafio: str) -> httpx.Response:
    return await c.post("/v1/auth/enviar-codigo", json={"desafio": desafio, "contato_id": 0})


def test_padroes_pensados_para_cgnat() -> None:
    s = Settings(jwt_secret="x" * 40)  # type: ignore[call-arg]
    assert (s.limite_ip_iniciar, s.limite_ip_enviar, s.limite_global_envios_hora) == (300, 60, 500)


async def test_CGNAT_varios_assinantes_no_mesmo_ip_nao_sao_bloqueados() -> None:
    c, _ = _cliente()
    async with c:
        respostas = [(await _iniciar(c)).status_code for _ in range(50)]
    assert set(respostas) == {200}


async def test_iniciar_limita_por_ip_quando_passa_do_configurado() -> None:
    c, _ = _cliente(limite_ip_iniciar=3)
    async with c:
        assert [(await _iniciar(c)).status_code for _ in range(3)] == [200] * 3
        r = await _iniciar(c)
    assert r.status_code == 429 and r.json()["detail"]["codigo"] == "LIMITE_DE_TENTATIVAS"
    assert int(r.headers["Retry-After"]) > 0


async def test_enviar_codigo_limita_por_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)  # isola do limite por documento
    c, _ = _cliente(limite_ip_enviar=2)
    async with c:
        desafio = (await _iniciar(c)).json()["desafio"]
        assert [(await _enviar(c, desafio)).status_code for _ in range(3)] == [204, 204, 429]


async def test_teto_global_de_envios_por_tenant(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)
    c, _ = _cliente(limite_global_envios_hora=2)
    async with c:
        real = (await _iniciar(c)).json()["desafio"]
        falso = (await _iniciar(c, CPF_FALSO)).json()["desafio"]
        assert (await _enviar(c, real)).status_code == 204
        assert (await _enviar(c, falso)).status_code == 204  # o envio fantasma também consome o teto
        r = await _enviar(c, real)
    assert r.status_code == 429 and r.json()["detail"]["codigo"] == "LIMITE_DE_TENTATIVAS"
    assert r.headers["Retry-After"] == "3600"


async def test_teto_global_registra_aviso_sem_dado_pessoal(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)
    c, _ = _cliente(limite_global_envios_hora=1)
    async with c:
        desafio = (await _iniciar(c)).json()["desafio"]
        await _enviar(c, desafio)
        await _enviar(c, desafio)
        await _enviar(c, desafio)
    avisos = [r.getMessage() for r in caplog.records if "teto" in r.getMessage().lower()]
    assert len(avisos) == 1 and CPF_ATIVO not in avisos[0] and "vips-fibra" in avisos[0]


async def test_header_de_ip_so_vale_quando_configurado() -> None:
    c, _ = _cliente(limite_ip_iniciar=3)
    async with c:
        for i in range(3):
            await _iniciar(c, **{"X-Real-IP": f"10.0.0.{i}"})
        r = await _iniciar(c, **{"X-Real-IP": "10.9.9.9"})  # trocar o header não zera o contador
    assert r.status_code == 429


async def test_ips_diferentes_pelo_header_configurado_tem_contadores_separados() -> None:
    c, _ = _cliente(ip_header="X-Real-IP", limite_ip_iniciar=2)
    async with c:
        assert [(await _iniciar(c, **{"X-Real-IP": "10.0.0.1"})).status_code for _ in range(2)] == [200, 200]
        assert (await _iniciar(c, **{"X-Real-IP": "10.0.0.1"})).status_code == 429
        assert (await _iniciar(c, **{"X-Real-IP": "10.0.0.2"})).status_code == 200


async def test_ip_nao_aparece_em_claro_no_store() -> None:
    c, store = _cliente(ip_header="X-Real-IP")
    async with c:
        await _iniciar(c, **{"X-Real-IP": "203.0.113.7"})
    assert store._dados and not any("203.0.113.7" in k for k in store._dados)
