from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
import pytest

from app.adapters.otp.dev_sender import DevOtpSender
from app.adapters.store.memory import MemoryStore
from app.config import Settings, TenantConfig
from app.container import Container
from app.main import criar_app
from tests.fakes import FakeErp, FakePush

SEGREDO = "x" * 40


@pytest.fixture
def erp() -> FakeErp:
    return FakeErp()


@pytest.fixture
def sender() -> DevOtpSender:
    return DevOtpSender()


@pytest.fixture
def push() -> FakePush:
    return FakePush()


@pytest.fixture
def container(erp: FakeErp, sender: DevOtpSender, push: FakePush) -> Container:
    settings = Settings(jwt_secret=SEGREDO)
    tenants = {
        "vips-fibra": TenantConfig("vips-fibra", "Vip's Fibra Cliente", "https://sgp.invalid", "app", "tok"),
        "outro": TenantConfig("outro", "Outro", "https://sgp2.invalid", "app", "tok"),
    }
    return Container.montar(
        settings, tenants, store=MemoryStore(), sender=sender, erps={"vips-fibra": erp, "outro": FakeErp()}, push=push
    )


@pytest.fixture
async def cliente(container: Container) -> AsyncIterator[httpx.AsyncClient]:
    app = criar_app(container)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://bff", headers={"X-Tenant": "vips-fibra"}) as c:
        yield c
