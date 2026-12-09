from __future__ import annotations

from typing import Any

import httpx

from app.ports.chat import ChatIndisponivel

_CAMPOS = ("id", "autor", "texto", "criada_em", "anexos")


class AbbyChatChat:
    """Chat do app pelas rotas internas do AbbyChat (rede dedicada, X-App-Key). Nunca registra texto nem documento."""

    def __init__(self, url: str, chave: str, http: httpx.AsyncClient | None = None) -> None:
        self._base = url.rstrip("/")
        self._cab = {"X-App-Key": chave}
        self._http = http or httpx.AsyncClient(timeout=10.0)

    async def _chamar(self, metodo: str, caminho: str, **kw: Any) -> Any:
        try:
            resp = await self._http.request(metodo, f"{self._base}{caminho}", headers=self._cab, **kw)
        except httpx.HTTPError:
            raise ChatIndisponivel("AbbyChat inacessível") from None  # a mensagem original pode trazer a URL/dados
        if resp.status_code >= 400:
            raise ChatIndisponivel(f"AbbyChat respondeu {resp.status_code}")
        try:
            return resp.json()
        except ValueError:
            raise ChatIndisponivel("Resposta inválida do AbbyChat") from None

    async def enviar(self, documento: str, nome: str | None, texto: str, client_msg_id: str) -> None:
        await self._chamar(
            "POST",
            "/internal/app-chat/message",
            json={"cpfcnpj": documento, "nome": nome, "texto": texto, "client_msg_id": client_msg_id},
        )

    async def historico(self, documento: str, apos: int, limite: int) -> list[dict[str, Any]]:
        dados = await self._chamar(
            "GET", "/internal/app-chat/messages", params={"cpfcnpj": documento, "apos": apos, "limite": limite}
        )
        if not isinstance(dados, list):
            raise ChatIndisponivel("Resposta fora do formato do AbbyChat")
        return [{k: m.get(k) for k in _CAMPOS} for m in dados if isinstance(m, dict)]
