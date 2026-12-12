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
MAX_IDADE_PENDENTE = 12 * 3600  # push financeiro que o Expo recusou: reenvia nas próximas varreduras por até 12 h
_TOKEN = re.compile(r"Expo(nent)?PushToken\[[A-Za-z0-9_\-]{10,60}\]")


def _h(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()[:32]


class NotificacoesService:
    """Chaves por documento usam o hash dele; só o índice `docs` e a fila `pendentes` guardam o documento
    (o job precisa dele para consultar o SGP)."""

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

    def _kd(self, nome: str, doc: str) -> str:
        return self._k(nome, _h(doc))

    async def _json(self, chave: str, padrao: object) -> object:
        bruto = await self._store.get(chave)
        return json.loads(bruto) if bruto else padrao

    # ---- tokens
    async def _tokens(self, doc: str) -> dict[str, dict[str, object]]:
        dados = await self._json(self._kd("tokens", doc), {})
        assert isinstance(dados, dict)
        return dados

    async def _gravar_tokens(self, doc: str, tokens: dict[str, dict[str, object]]) -> None:
        if tokens:
            await self._store.set(self._kd("tokens", doc), json.dumps(tokens), TTL_TOKENS)
            await self._store.sadd(self._k("docs"), doc)
        else:
            await self._store.delete(self._kd("tokens", doc))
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

    # ---- central: lista (atômica) + conjunto de lidas, sem ler-modificar-gravar
    async def _itens(self, doc: str) -> list[dict[str, object]]:
        return [json.loads(r) for r in await self._store.lrange(self._kd("central", doc))]

    async def notificar(self, doc: str, categoria: str, titulo: str, corpo: str, destino: str) -> Notificacao:
        """Grava na central SEMPRE; manda o push só se a categoria opcional não foi desativada (RN-63)."""
        if categoria not in CATEGORIAS or destino not in DESTINOS:
            raise NotificacaoInvalida("categoria ou destino")
        n = Notificacao(uuid.uuid4().hex[:12], categoria, titulo, corpo, int(self._agora()), False, destino)
        item = asdict(n)
        item.pop("lida")  # "lida" mora no conjunto `lidas`
        await self._store.lpush(self._kd("central", doc), json.dumps(item), MAX_CENTRAL, TTL_CENTRAL)
        if categoria in OPCIONAIS and not (await self.preferencias(doc))[categoria]:
            return n
        if not await self._enviar(doc, n) and categoria == "financeiro":
            await self._store.sadd(self._k("pendentes"), f"{doc}|{n.id}", MAX_IDADE_PENDENTE)
        return n

    async def _enviar(self, doc: str, n: Notificacao) -> bool:
        """Manda o push aos aparelhos ativos. False só se o serviço de push falhou (vale tentar de novo)."""
        tokens = await self._tokens_ativos(doc)
        if not tokens:
            return True
        mensagens = [MensagemPush(t, n.titulo, n.corpo, {"destino": n.destino, "id": n.id}) for t in tokens]
        ok, invalidos = True, []
        try:
            invalidos = await self._push.enviar(mensagens)
        except PushIndisponivel as exc:
            log.warning("Push indisponível (tenant=%s)", self._tenant)  # a notificação já está na central
            ok, invalidos = False, exc.invalidos
        if invalidos:
            restantes = {f: v for f, v in (await self._tokens(doc)).items() if v.get("token") not in invalidos}
            await self._gravar_tokens(doc, restantes)
        return ok

    async def reenviar_pendentes(self) -> int:
        """Reenvia os push financeiros que o Expo recusou (o job roda 2 vezes por dia). Devolve quantos saíram."""
        enviados = 0
        for membro in sorted(await self._store.smembers(self._k("pendentes"))):
            doc, _, nid = membro.partition("|")
            itens, _ = await self.listar(doc)
            n = next((i for i in itens if i.id == nid), None)
            if n is None or self._agora() - n.criada_em > MAX_IDADE_PENDENTE:
                await self._store.srem(self._k("pendentes"), membro)
            elif await self._enviar(doc, n):
                await self._store.srem(self._k("pendentes"), membro)
                enviados += 1
        return enviados

    async def listar(self, doc: str) -> tuple[list[Notificacao], int]:
        lidas = await self._store.smembers(self._kd("lidas", doc))
        itens = [Notificacao(**{**i, "lida": i["id"] in lidas}) for i in await self._itens(doc)]  # type: ignore[arg-type]
        return itens, sum(1 for i in itens if not i.lida)

    async def marcar_lidas(self, doc: str, ids: list[str] | None) -> None:
        """`ids=None` marca todas. Só vale para ids que estão na central."""
        existentes = {str(i["id"]) for i in await self._itens(doc)}
        for i in existentes if ids is None else existentes & set(ids):
            await self._store.sadd(self._kd("lidas", doc), i, TTL_CENTRAL)

    # ---- preferências (só as categorias opcionais)
    async def _desativadas(self, doc: str) -> list[str]:
        dados = await self._json(self._kd("prefs", doc), [])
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
            await self._store.set(self._kd("prefs", doc), json.dumps(off), TTL_CENTRAL)
        else:
            await self._store.delete(self._kd("prefs", doc))

    # ---- uma vez só (job de lembretes e limite do push do chat)
    async def primeira_vez(self, doc: str, chave: str, janela_segundos: int) -> bool:
        """True só na primeira chamada dentro da janela (atômico). Guarda o nome da marca para a exclusão de dados."""
        completa = self._k("uma-vez", _h(doc), chave)
        primeira = await self._store.incr(completa, janela_segundos) == 1
        if primeira:
            await self._store.sadd(self._kd("marcas", doc), completa, janela_segundos)
        return primeira

    async def ja_marcado(self, doc: str, chave: str) -> bool:
        """Só consulta (sem marcar) uma chave de `primeira_vez`."""
        return await self._store.get(self._k("uma-vez", _h(doc), chave)) is not None

    # ---- exclusão de dados (RN-31)
    async def excluir(self, doc: str) -> None:
        for m in await self._store.smembers(self._kd("marcas", doc)):
            await self._store.delete(m)
        for nome in ("tokens", "central", "lidas", "prefs", "marcas"):
            await self._store.delete(self._kd(nome, doc))
        await self._store.srem(self._k("docs"), doc)
        for membro in await self._store.smembers(self._k("pendentes")):
            if membro.startswith(f"{doc}|"):
                await self._store.srem(self._k("pendentes"), membro)
