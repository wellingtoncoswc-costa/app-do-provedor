"""Limite de tentativas por IP em iniciar e enviar-codigo (mitiga enumeração e disparo em massa)."""

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.store.memory import MemoryStore
from app.config import Settings, TenantConfig
from app.container import Container
from app.main import criar_app
from app.services import auth as auth_mod
from tests.fakes import CPF_ATIVO, FakeErp


def _cliente(ip_header: str | None = None) -> tuple[httpx.AsyncClient, MemoryStore]:
    store = MemoryStore()
    settings = Settings(jwt_secret="x" * 40, ip_header=ip_header)  # type: ignore[call-arg]
    tenants = {"vips-fibra": TenantConfig("vips-fibra", "Vip's", "https://sgp.invalid", "app", "tok")}
    container = Container.montar(settings, tenants, store=store, sender=DevOtpSender(), erps={"vips-fibra": FakeErp()})
    transport = httpx.ASGITransport(app=criar_app(container))
    return httpx.AsyncClient(transport=transport, base_url="http://bff", headers={"X-Tenant": "vips-fibra"}), store


async def _iniciar(c: httpx.AsyncClient, **headers: str) -> httpx.Response:
    return await c.post("/v1/auth/iniciar", json={"documento": CPF_ATIVO}, headers=headers)


async def test_iniciar_limita_por_ip() -> None:
    c, _ = _cliente()
    async with c:
        for _ in range(auth_mod.LIMITE_IP_INICIAR):
            assert (await _iniciar(c)).status_code == 200
        r = await _iniciar(c)
    assert r.status_code == 429 and r.json()["detail"]["codigo"] == "LIMITE_DE_TENTATIVAS"
    assert int(r.headers["Retry-After"]) > 0


async def test_enviar_codigo_limita_por_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_mod, "MAX_ENVIOS", 1000)  # isola o limite por IP do limite por documento
    c, _ = _cliente()
    async with c:
        desafio = (await _iniciar(c)).json()["desafio"]
        corpo = {"desafio": desafio, "contato_id": 0}
        status = [
            (await c.post("/v1/auth/enviar-codigo", json=corpo)).status_code
            for _ in range(auth_mod.LIMITE_IP_ENVIAR + 1)
        ]
    assert status == [204] * auth_mod.LIMITE_IP_ENVIAR + [429]


async def test_header_de_ip_so_vale_quando_configurado() -> None:
    c, _ = _cliente(ip_header=None)
    async with c:
        for i in range(auth_mod.LIMITE_IP_INICIAR):
            await _iniciar(c, **{"X-Real-IP": f"10.0.0.{i}"})
        r = await _iniciar(c, **{"X-Real-IP": "10.9.9.9"})  # trocar o header não zera o contador
    assert r.status_code == 429


async def test_ips_diferentes_pelo_header_configurado_tem_contadores_separados() -> None:
    c, _ = _cliente(ip_header="X-Real-IP")
    async with c:
        for _ in range(auth_mod.LIMITE_IP_INICIAR):
            assert (await _iniciar(c, **{"X-Real-IP": "10.0.0.1"})).status_code == 200
        assert (await _iniciar(c, **{"X-Real-IP": "10.0.0.1"})).status_code == 429
        assert (await _iniciar(c, **{"X-Real-IP": "10.0.0.2"})).status_code == 200


async def test_ip_nao_aparece_em_claro_no_store() -> None:
    c, store = _cliente(ip_header="X-Real-IP")
    async with c:
        await _iniciar(c, **{"X-Real-IP": "203.0.113.7"})
    assert store._dados and not any("203.0.113.7" in k for k in store._dados)
