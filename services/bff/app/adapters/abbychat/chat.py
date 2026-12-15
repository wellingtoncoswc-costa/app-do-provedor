from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

import httpx

from app.domain.midia import TIPOS_SERVIVEIS
from app.ports.chat import AnexoNaoEncontrado, AnexoRecusado, ChatIndisponivel

_CAMPOS = ("id", "autor", "texto", "criada_em", "anexos")
_CAMPOS_ANEXO = ("indice", "tipo", "nome", "mime", "tamanho_bytes", "disponivel")  # nunca URL nem código de Pix
_RECUSAS = {415: "TIPO_NAO_SUPORTADO", 413: "ARQUIVO_GRANDE", 429: "COTA_DIARIA"}
MAX_DOWNLOAD = 20 * 1024 * 1024  # acima disto não repassa (RN-51 limita o envio do assinante a 10 MB)


def _como_utc(valor: Any) -> Any:
    """O AbbyChat grava `utcnow()` e serializa sem fuso ("2026-12-15T08:20:00"); sem o `Z` o app lê como hora local."""
    if isinstance(valor, str):
        try:
            if datetime.fromisoformat(valor).tzinfo is None:
                return valor + "Z"
        except ValueError:
            pass
    return valor


class _Baixado:
    def __init__(self, resp: httpx.Response, tipo: str, tamanho: int) -> None:
        self._resp, self.tipo, self.tamanho = resp, tipo, tamanho

    def iterar(self) -> AsyncIterator[bytes]:
        return self._resp.aiter_bytes()

    async def fechar(self) -> None:
        await self._resp.aclose()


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
        saida = [{k: m.get(k) for k in _CAMPOS} for m in dados if isinstance(m, dict)]
        for m in saida:
            m["criada_em"] = _como_utc(m.get("criada_em"))
            bruto: Any = m.get("anexos")
            lista = bruto if isinstance(bruto, list) else []
            m["anexos"] = [{k: a.get(k) for k in _CAMPOS_ANEXO} for a in lista if isinstance(a, dict)]
        return saida

    async def enviar_anexo(
        self, documento: str, legenda: str | None, client_msg_id: str, nome: str, dados: bytes, mime: str
    ) -> None:
        campos = {"cpfcnpj": documento, "client_msg_id": client_msg_id}
        if legenda:
            campos["legenda"] = legenda
        try:
            resp = await self._http.post(
                f"{self._base}/internal/app-chat/media",
                data=campos,
                files={"file": (nome, dados, mime)},
                headers=self._cab,
            )
        except httpx.HTTPError:
            raise ChatIndisponivel("AbbyChat inacessível") from None
        if resp.status_code in _RECUSAS:
            raise AnexoRecusado(_RECUSAS[resp.status_code])
        if resp.status_code >= 400:
            raise ChatIndisponivel(f"AbbyChat respondeu {resp.status_code}")

    async def baixar_anexo(self, documento: str, mensagem_id: int, indice: int) -> _Baixado:
        """Abre o download em stream. Quem chama DEVE chamar `fechar()`. Tipo fora da lista ou grande demais: recusa."""
        req = self._http.build_request(
            "GET",
            f"{self._base}/internal/app-chat/media/{int(mensagem_id)}/{int(indice)}",
            params={"cpfcnpj": documento},
            headers=self._cab,
        )
        try:
            resp = await self._http.send(req, stream=True)
        except httpx.HTTPError:
            raise ChatIndisponivel("AbbyChat inacessível") from None
        if resp.status_code == 404:
            await resp.aclose()
            raise AnexoNaoEncontrado()
        tipo = resp.headers.get("content-type", "").split(";")[0].strip().lower()
        try:
            tamanho = int(resp.headers.get("content-length") or 0)
        except ValueError:
            tamanho = MAX_DOWNLOAD + 1
        if resp.status_code >= 400 or tipo not in TIPOS_SERVIVEIS or tamanho > MAX_DOWNLOAD:
            await resp.aclose()
            raise ChatIndisponivel(f"AbbyChat respondeu {resp.status_code}")
        return _Baixado(resp, tipo, tamanho)
