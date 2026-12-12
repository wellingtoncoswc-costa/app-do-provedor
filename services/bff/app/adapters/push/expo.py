from __future__ import annotations

from collections.abc import Sequence

import httpx

from app.ports.push import MensagemPush, PushIndisponivel

URL = "https://exp.host/--/api/v2/push/send"
LOTE = 100  # limite da API do Expo por requisição


class ExpoPush:
    """Expo Push (FCM/APNs). Nunca registra token nem texto: a exceção não carrega o corpo da resposta."""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None, url: str = URL) -> None:
        self._url = url
        self._cli = httpx.AsyncClient(timeout=10, transport=transport)

    async def enviar(self, mensagens: Sequence[MensagemPush]) -> list[str]:
        invalidos: list[str] = []
        for i in range(0, len(mensagens), LOTE):
            lote = mensagens[i : i + LOTE]
            corpo = [
                {"to": m.token, "title": m.titulo, "body": m.corpo, "data": m.dados, "sound": "default"} for m in lote
            ]
            try:
                resp = await self._cli.post(self._url, json=corpo, headers={"Accept": "application/json"})
                resp.raise_for_status()
                resultados = resp.json()["data"]
                if len(resultados) != len(lote):
                    raise ValueError("resposta com tamanho diferente do lote")
                for m, r in zip(lote, resultados, strict=True):
                    detalhes = r.get("details")
                    erro = detalhes.get("error") if isinstance(detalhes, dict) else None
                    if r.get("status") == "error" and erro == "DeviceNotRegistered":
                        invalidos.append(m.token)
            except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError) as exc:
                raise PushIndisponivel(invalidos) from exc
        return invalidos
