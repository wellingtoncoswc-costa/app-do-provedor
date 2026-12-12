"""Notificações do app (T11): tokens de push, central, preferências e envio (RF-054, RF-064, RF-065, RN-63)."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import asdict

from app.domain.notificacoes import CATEGORIAS, DESTINOS, OPCIONAIS, Notificacao, NotificacaoInvalida
from app.ports.otp import KeyValueStore
from app.ports.push import MensagemPush, PushIndisponivel, PushPort

log = logging.getLogger(__name__)

MAX_CENTRAL = 50
TTL_CENTRAL = 90 * 24 * 3600
TTL_TOKENS = 90 * 24 * 3600  # igual ao refresh: o token some junto com o aparelho que não volta
_TOKEN = re.compile(r"Expo(nent)?PushToken\[[A-Za-z0-9_\-]{10,60}\]")


def _h(doc: str) -> str:
    return hashlib.sha256(doc.encode()).hexdigest()[:32]


class NotificacoesService:
    def __init__(
        self,
        store: KeyValueStore,
        push: PushPort,
        tenant_id: str,
        familia_ativa: Callable[[str], Awaitable[bool]],
        agora: Callable[[], float] = time.time,
    ) -> None:
        self._store, self._push, self._tenant = store, push, tenant_id
        self._familia_ativa, self._agora = familia_ativa, agora

    def _k(self, *partes: str) -> str:
        return ":".join(("notif", self._tenant, *partes))

    async def _json(self, chave: str, padrao: object) -> object:
        bruto = await self._store.get(chave)
        return json.loads(bruto) if bruto else padrao

    # ---- tokens
    async def _tokens(self, doc: str) -> dict[str, dict[str, object]]:
        dados = await self._json(self._k("tokens", doc), {})
        assert isinstance(dados, dict)
        return dados

    async def _gravar_tokens(self, doc: str, tokens: dict[str, dict[str, object]]) -> None:
        if tokens:
            await self._store.set(self._k("tokens", doc), json.dumps(tokens), TTL_TOKENS)
            await self._store.sadd(self._k("docs"), doc)
        else:
            await self._store.delete(self._k("tokens", doc))
            await self._store.srem(self._k("docs"), doc)

    async def registrar_token(self, doc: str, familia: str, token: str, plataforma: str) -> None:
        if not _TOKEN.fullmatch(token) or plataforma not in ("android", "ios"):
            raise NotificacaoInvalida("token")
        # um token pertence a um aparelho (e a um documento) só: quem o tinha antes, de qualquer documento, o perde
        dono = self._k("token-de", _h(token))
        anterior = await self._store.get(dono)
        if anterior and anterior != doc:
            await self._retirar_token(anterior, token)
        await self._store.set(dono, doc, TTL_TOKENS)
        # só ficam as famílias ainda ativas: token de aparelho revogado não vive para sempre
        tokens = {
            f: v
            for f, v in (await self._tokens(doc)).items()
            if v.get("token") != token and await self._familia_ativa(f)
        }
        tokens[familia] = {"token": token, "plataforma": plataforma, "em": int(self._agora())}
        await self._gravar_tokens(doc, tokens)

    async def _retirar_token(self, doc: str, token: str) -> None:
        restantes = {f: v for f, v in (await self._tokens(doc)).items() if v.get("token") != token}
        await self._gravar_tokens(doc, restantes)

    async def remover_token(self, doc: str, familia: str) -> None:
        tokens = await self._tokens(doc)
        if tokens.pop(familia, None) is not None:
            await self._gravar_tokens(doc, tokens)

    async def _tokens_ativos(self, doc: str) -> list[str]:
        return [str(v["token"]) for f, v in (await self._tokens(doc)).items() if await self._familia_ativa(f)]

    async def tem_push(self, doc: str) -> bool:
        """True se há aparelho ativo com token. Se não há, tira o documento do índice que o job percorre."""
        if await self._tokens_ativos(doc):
            return True
        await self._store.srem(self._k("docs"), doc)
        return False

    async def documentos_com_push(self) -> list[str]:
        return sorted(await self._store.smembers(self._k("docs")))

    # ---- central
    async def _central(self, doc: str) -> list[dict[str, object]]:
        dados = await self._json(self._k("central", doc), [])
        assert isinstance(dados, list)
        return dados

    async def notificar(self, doc: str, categoria: str, titulo: str, corpo: str, destino: str) -> Notificacao:
        """Grava na central SEMPRE; manda o push só se a categoria opcional não foi desativada (RN-63)."""
        if categoria not in CATEGORIAS or destino not in DESTINOS:
            raise NotificacaoInvalida("categoria ou destino")
        n = Notificacao(uuid.uuid4().hex[:12], categoria, titulo, corpo, int(self._agora()), False, destino)
        central = [asdict(n), *await self._central(doc)][:MAX_CENTRAL]
        await self._store.set(self._k("central", doc), json.dumps(central), TTL_CENTRAL)
        if categoria in OPCIONAIS and not (await self.preferencias(doc))[categoria]:
            return n
        tokens = await self._tokens_ativos(doc)
        if not tokens:
            return n
        mensagens = [MensagemPush(t, titulo, corpo, {"destino": destino, "id": n.id}) for t in tokens]
        invalidos: list[str] = []
        try:
            invalidos = await self._push.enviar(mensagens)
        except PushIndisponivel as exc:
            log.warning("Push indisponível (tenant=%s)", self._tenant)  # a notificação já está na central
            invalidos = exc.invalidos
        if invalidos:
            restantes = {f: v for f, v in (await self._tokens(doc)).items() if v.get("token") not in invalidos}
            await self._gravar_tokens(doc, restantes)
        return n

    async def listar(self, doc: str) -> tuple[list[Notificacao], int]:
        itens = [Notificacao(**i) for i in await self._central(doc)]  # type: ignore[arg-type]
        return itens, sum(1 for i in itens if not i.lida)

    async def marcar_lidas(self, doc: str, ids: list[str] | None) -> None:
        """`ids=None` marca todas."""
        central = await self._central(doc)
        for i in central:
            if ids is None or i["id"] in ids:
                i["lida"] = True
        await self._store.set(self._k("central", doc), json.dumps(central), TTL_CENTRAL)

    # ---- preferências (só as categorias opcionais)
    async def _desativadas(self, doc: str) -> list[str]:
        dados = await self._json(self._k("prefs", doc), [])
        assert isinstance(dados, list)
        return [str(c) for c in dados]

    async def preferencias(self, doc: str) -> dict[str, bool]:
        off = await self._desativadas(doc)
        return {c: c not in off for c in OPCIONAIS}

    async def definir_preferencias(self, doc: str, novas: dict[str, bool]) -> None:
        if any(c not in OPCIONAIS for c in novas):
            raise NotificacaoInvalida("categoria obrigatória ou desconhecida")  # RN-63
        atual = await self.preferencias(doc) | novas
        off = [c for c, ativa in atual.items() if not ativa]
        if off:
            await self._store.set(self._k("prefs", doc), json.dumps(off), TTL_CENTRAL)
        else:
            await self._store.delete(self._k("prefs", doc))

    async def ja_marcado(self, doc: str, chave: str) -> bool:
        """Só consulta (sem marcar) uma chave de `primeira_vez`."""
        return await self._store.get(self._k("uma-vez", _h(doc), chave)) is not None

    # ---- uma vez só (job de lembretes e limite do push do chat)
    async def primeira_vez(self, doc: str, chave: str, janela_segundos: int) -> bool:
        """True só na primeira chamada dentro da janela. Chave por hash do documento (sem CPF)."""
        return await self._store.incr(self._k("uma-vez", _h(doc), chave), janela_segundos) == 1

    # ---- exclusão de dados (RN-31)
    async def excluir(self, doc: str) -> None:
        for chave in (self._k("tokens", doc), self._k("central", doc), self._k("prefs", doc)):
            await self._store.delete(chave)
        await self._store.srem(self._k("docs"), doc)
        await self._store.delete(self._k("uma-vez", _h(doc), "base"))  # volta a valer a 1ª varredura
