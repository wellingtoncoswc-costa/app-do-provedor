from __future__ import annotations

import re

import httpx

from app.domain.models import Contato, TipoContato
from app.ports.otp import CanalNaoSuportado, OtpIndisponivel


class AbbyChatOtpSender:
    """Envia o OTP por WhatsApp pela rota interna do AbbyChat. O código só vai no corpo; nunca em log ou exceção."""

    def __init__(self, url: str, chave: str, http: httpx.AsyncClient | None = None) -> None:
        self._url = url
        self._chave = chave
        self._http = http or httpx.AsyncClient(timeout=10.0)

    async def enviar(self, contato: Contato, codigo: str, nome_app: str) -> None:
        if contato.tipo not in (TipoContato.WHATSAPP, TipoContato.CELULAR):
            raise CanalNaoSuportado(contato.tipo.value)
        digitos = re.sub(r"\D", "", contato.valor)
        telefone = digitos if digitos.startswith("55") and len(digitos) >= 12 else f"55{digitos}"
        try:
            resp = await self._http.post(
                self._url, json={"to": telefone, "code": codigo}, headers={"X-App-Key": self._chave}
            )
        except httpx.HTTPError as exc:
            raise OtpIndisponivel("AbbyChat inacessível") from exc
        if resp.status_code >= 400:
            raise OtpIndisponivel(f"AbbyChat respondeu {resp.status_code}")
