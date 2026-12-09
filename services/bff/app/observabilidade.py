"""Logs estruturados e Sentry para produção, sem dado pessoal.

- Um log JSON por requisição: método, *template* da rota, status, duração e request id. Nunca o caminho real
  (traz IDs de sessão), a query string, o IP nem o corpo (CPF e código OTP).
- Exceções entram no log só com tipo e local (arquivo:linha), nunca com a mensagem.
- Sentry 3.x: `send_default_pii` foi removido e os padrões novos coletam bem mais (corpos, headers, variáveis
  locais dos frames), então tudo é desligado explicitamente e `limpar_evento` age como segunda barreira.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import sentry_sdk
from fastapi import Request, Response
from sentry_sdk.types import Event, Hint
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.config import Settings

log_acesso = logging.getLogger("bff.acesso")
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


class FormatadorJson(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        dados: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "nivel": record.levelname.lower(),
            "logger": record.name,
        }
        extra = getattr(record, "dados", None)
        if isinstance(extra, dict):
            dados.update(extra)
        else:
            dados["msg"] = record.getMessage()
        if record.exc_info and record.exc_info[0] is not None:
            tb = record.exc_info[2]
            while tb is not None and tb.tb_next is not None:
                tb = tb.tb_next
            local = f" @ {os.path.basename(tb.tb_frame.f_code.co_filename)}:{tb.tb_lineno}" if tb else ""
            dados["erro"] = f"{record.exc_info[0].__name__}{local}"
        return json.dumps(dados, ensure_ascii=False)


def configurar_logs(nivel: str = "INFO") -> None:
    """Logs em JSON no stdout (o Docker coleta). O log de acesso do Uvicorn fica desligado: usamos o nosso."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(FormatadorJson())
    raiz = logging.getLogger()
    raiz.handlers[:] = [handler]
    raiz.setLevel(nivel.upper())
    logging.getLogger("uvicorn.access").disabled = True
    logging.getLogger("httpx").setLevel(logging.WARNING)  # o httpx loga URLs completas


class RegistroDeAcesso(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        recebido = request.headers.get("x-request-id", "")
        rid = recebido if _REQUEST_ID.match(recebido) else uuid.uuid4().hex
        inicio = time.perf_counter()
        status = 500
        try:
            resposta = await call_next(request)
            status = resposta.status_code
            resposta.headers["X-Request-ID"] = rid
            return resposta
        finally:
            rota = getattr(request.scope.get("route"), "path", None) or "desconhecida"
            log_acesso.info(
                "requisicao",
                extra={
                    "dados": {
                        "evento": "requisicao",
                        "metodo": request.method,
                        "rota": rota,
                        "status": status,
                        "ms": round((time.perf_counter() - inicio) * 1000, 1),
                        "request_id": rid,
                    }
                },
            )


def limpar_evento(evento: Event, dica: Hint) -> Event | None:
    """Segunda barreira antes do envio ao Sentry: tira corpo, headers, cookies, query, usuário e mensagens."""
    req = evento.get("request")
    if isinstance(req, dict):
        for chave in ("data", "headers", "cookies", "query_string", "env"):
            req.pop(chave, None)
        url = req.get("url")
        if isinstance(url, str):
            req["url"] = url.split("?", 1)[0]
    evento.pop("user", None)
    for exc in (evento.get("exception") or {}).get("values", []):
        exc.pop("value", None)
        for frame in (exc.get("stacktrace") or {}).get("frames", []):
            frame.pop("vars", None)
    return evento


def iniciar_sentry(settings: Settings) -> bool:
    if not settings.sentry_dsn:
        return False
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.ambiente,
        before_send=limpar_evento,
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "off"}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            "queues": False,
            "stack_frame_variables": False,
        },
    )
    return True
