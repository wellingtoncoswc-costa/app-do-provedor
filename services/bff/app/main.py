from __future__ import annotations

import os

from dotenv import dotenv_values
from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse

from app.api.admin_routes import router as admin_router
from app.api.chat_routes import router as chat_router
from app.api.notificacoes_routes import router as notificacoes_router
from app.api.routes import router
from app.api.velocidade_routes import router as velocidade_router
from app.config import Settings, carregar_tenants
from app.container import Container
from app.observabilidade import RegistroDeAcesso, configurar_logs, iniciar_sentry


def criar_app(container: Container | None = None) -> FastAPI:
    if container is None:
        settings = Settings()
        configurar_logs(settings.log_nivel)
        iniciar_sentry(settings)
        container = Container.montar(
            settings,
            carregar_tenants(
                settings.tenants_file, {**{k: v for k, v in dotenv_values(".env").items() if v}, **os.environ}
            ),
        )
    # Fora de dev o esquema da API não fica público (/docs, /redoc, /openapi.json).
    docs = None if container.ambiente != "dev" else "/docs"
    app = FastAPI(
        title="Abby Assinante BFF",
        version="0.1.0",
        docs_url=docs,
        redoc_url=None if docs is None else "/redoc",
        openapi_url=None if docs is None else "/openapi.json",
    )
    app.add_middleware(RegistroDeAcesso)
    app.state.container = container
    app.include_router(router)
    app.include_router(chat_router)
    app.include_router(notificacoes_router)
    app.include_router(velocidade_router)
    app.include_router(admin_router)

    @app.api_route("/saude", methods=["GET", "HEAD"], include_in_schema=False)
    async def saude() -> dict[str, str]:  # HEAD: monitores de disponibilidade costumam usá-lo
        return {"status": "ok"}

    @app.api_route("/pronto", methods=["GET", "HEAD"], include_in_schema=False)
    async def pronto() -> Response:
        """Readiness: o Redis responde? Sem detalhes na resposta (podem trazer host e credenciais)."""
        try:
            if container.store is not None:
                await container.store.get("pronto")
        except Exception:
            return JSONResponse({"status": "indisponivel"}, status_code=503)
        return JSONResponse({"status": "ok"})

    return app
