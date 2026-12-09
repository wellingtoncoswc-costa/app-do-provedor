from __future__ import annotations

import os

from dotenv import dotenv_values
from fastapi import FastAPI

from app.api.routes import router
from app.config import Settings, carregar_tenants
from app.container import Container


def criar_app(container: Container | None = None) -> FastAPI:
    app = FastAPI(title="Abby Assinante BFF", version="0.1.0")
    if container is None:
        settings = Settings()
        container = Container.montar(
            settings,
            carregar_tenants(
                settings.tenants_file, {**{k: v for k, v in dotenv_values(".env").items() if v}, **os.environ}
            ),
        )
    app.state.container = container
    app.include_router(router)

    @app.get("/saude", include_in_schema=False)
    async def saude() -> dict[str, str]:
        return {"status": "ok"}

    return app
