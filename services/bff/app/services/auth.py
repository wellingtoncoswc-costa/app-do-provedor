"""Login por CPF/CNPJ + código de uso único (RN-01 a RN-04, RN-09).

- O código tem 6 dígitos, vale 5 min, aceita 5 tentativas; depois, bloqueio de 15 min.
- No máximo 3 envios de código a cada 15 min por documento.
- Access token JWT de 15 min; refresh opaco e rotativo de 90 dias, vinculado ao aparelho,
  com detecção de reuso (reuso revoga a família inteira).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass

import jwt

from app.domain.documento import normalizar_documento
from app.domain.models import Cliente, Contato, TipoContato
from app.ports.erp import ErpPort
from app.ports.otp import KeyValueStore, OtpSender

OTP_TTL = 5 * 60
DESAFIO_TTL = 10 * 60
MAX_TENTATIVAS = 5
BLOQUEIO_TTL = 15 * 60
MAX_ENVIOS = 3
JANELA_ENVIOS = 15 * 60


class AuthErro(Exception):
    codigo = "ERRO_AUTENTICACAO"
    status = 400


class DesafioInvalido(AuthErro):
    codigo = "DESAFIO_INVALIDO"


class CodigoInvalido(AuthErro):
    codigo = "CODIGO_INVALIDO"
    status = 401


class Bloqueado(AuthErro):
    codigo = "BLOQUEADO_TEMPORARIAMENTE"
    status = 429


class LimiteEnvios(AuthErro):
    codigo = "LIMITE_DE_ENVIOS"
    status = 429


class SemContratoAcessivel(AuthErro):
    codigo = "CONTRATOS_CANCELADOS"
    status = 403


class SessaoInvalida(AuthErro):
    codigo = "SESSAO_INVALIDA"
    status = 401


@dataclass(frozen=True)
class ContatoOpcao:
    id: int
    tipo: str
    mascarado: str


@dataclass(frozen=True)
class Tokens:
    access_token: str
    refresh_token: str
    expira_em: int


def _h(valor: str) -> str:
    return hashlib.sha256(valor.encode()).hexdigest()


class AuthService:
    def __init__(
        self,
        tenant_id: str,
        nome_app: str,
        erp: ErpPort,
        store: KeyValueStore,
        sender: OtpSender,
        jwt_secret: str,
        access_ttl: int,
        refresh_ttl: int,
    ) -> None:
        self.tenant_id = tenant_id
        self.nome_app = nome_app
        self._erp = erp
        self._store = store
        self._sender = sender
        self._secret = jwt_secret
        self._access_ttl = access_ttl
        self._refresh_ttl = refresh_ttl

    def _k(self, *partes: str) -> str:
        return ":".join(("auth", self.tenant_id, *partes))

    async def iniciar(self, documento: str) -> tuple[str, list[ContatoOpcao]]:
        doc = normalizar_documento(documento)
        cliente = await self._erp.buscar_cliente(doc)
        contatos: list[Contato] = list(cliente.contatos) if cliente else []
        desafio = secrets.token_urlsafe(24)
        await self._store.set(
            self._k("desafio", desafio),
            json.dumps({"doc": doc, "contatos": [[c.tipo.value, c.valor] for c in contatos]}),
            DESAFIO_TTL,
        )
        opcoes = [ContatoOpcao(i, c.tipo.value, c.mascarado()) for i, c in enumerate(contatos)]
        return desafio, opcoes

    async def _desafio(self, desafio: str) -> dict[str, object]:
        bruto = await self._store.get(self._k("desafio", desafio))
        if bruto is None:
            raise DesafioInvalido()
        dados: dict[str, object] = json.loads(bruto)
        return dados

    async def enviar_codigo(self, desafio: str, contato_id: int) -> None:
        dados = await self._desafio(desafio)
        contatos = dados["contatos"]
        assert isinstance(contatos, list)
        if not 0 <= contato_id < len(contatos):
            raise DesafioInvalido()
        doc = str(dados["doc"])
        if await self._store.get(self._k("bloqueio", doc)):
            raise Bloqueado()
        if await self._store.incr(self._k("envios", doc), JANELA_ENVIOS) > MAX_ENVIOS:
            raise LimiteEnvios()
        tipo, valor = contatos[contato_id]
        codigo = f"{secrets.randbelow(1_000_000):06d}"
        await self._store.set(self._k("otp", desafio), _h(desafio + codigo), OTP_TTL)
        await self._store.delete(self._k("tentativas", desafio))
        await self._sender.enviar(Contato(TipoContato(tipo), valor), codigo, self.nome_app)

    async def verificar(self, desafio: str, codigo: str, dispositivo: str) -> tuple[Tokens, Cliente]:
        dados = await self._desafio(desafio)
        doc = str(dados["doc"])
        if await self._store.get(self._k("bloqueio", doc)):
            raise Bloqueado()
        esperado = await self._store.get(self._k("otp", desafio))
        if esperado is None:
            raise CodigoInvalido()
        if await self._store.incr(self._k("tentativas", desafio), OTP_TTL) > MAX_TENTATIVAS:
            await self._store.set(self._k("bloqueio", doc), "1", BLOQUEIO_TTL)
            await self._store.delete(self._k("otp", desafio))
            raise Bloqueado()
        if not hmac.compare_digest(esperado, _h(desafio + codigo.strip())):
            raise CodigoInvalido()
        await self._store.delete(self._k("otp", desafio))
        await self._store.delete(self._k("desafio", desafio))
        cliente = await self._cliente_com_acesso(doc)
        familia = secrets.token_urlsafe(12)
        return await self._emitir(cliente, dispositivo, familia), cliente

    async def _cliente_com_acesso(self, doc: str) -> Cliente:
        cliente = await self._erp.buscar_cliente(doc)
        if cliente is None or not any(c.acessivel for c in cliente.contratos):
            raise SemContratoAcessivel()
        return cliente

    async def _emitir(self, cliente: Cliente, dispositivo: str, familia: str) -> Tokens:
        agora = int(time.time())
        contratos = [c.id for c in cliente.contratos if c.acessivel]
        access = jwt.encode(
            {
                "sub": cliente.documento,
                "ten": self.tenant_id,
                "ctr": contratos,
                "dev": dispositivo,
                "typ": "access",
                "iat": agora,
                "exp": agora + self._access_ttl,
            },
            self._secret,
            algorithm="HS256",
        )
        refresh = secrets.token_urlsafe(48)
        await self._store.set(
            self._k("refresh", _h(refresh)),
            json.dumps({"doc": cliente.documento, "dev": dispositivo, "fam": familia}),
            self._refresh_ttl,
        )
        return Tokens(access, refresh, agora + self._access_ttl)

    async def renovar(self, refresh: str, dispositivo: str) -> Tokens:
        chave = self._k("refresh", _h(refresh))
        bruto = await self._store.get(chave)
        if bruto is None:
            usado = await self._store.get(self._k("refresh-usado", _h(refresh)))
            if usado:  # reuso de token já trocado: revoga a família inteira
                await self._store.set(self._k("familia-revogada", usado), "1", self._refresh_ttl)
            raise SessaoInvalida()
        dados = json.loads(bruto)
        if dados["dev"] != dispositivo or await self._store.get(self._k("familia-revogada", dados["fam"])):
            raise SessaoInvalida()
        await self._store.delete(chave)
        await self._store.set(self._k("refresh-usado", _h(refresh)), dados["fam"], self._refresh_ttl)
        cliente = await self._cliente_com_acesso(dados["doc"])
        return await self._emitir(cliente, dispositivo, dados["fam"])

    def decodificar(self, access: str) -> dict[str, object]:
        try:
            dados: dict[str, object] = jwt.decode(access, self._secret, algorithms=["HS256"])
        except jwt.PyJWTError as exc:
            raise SessaoInvalida() from exc
        if dados.get("typ") != "access":
            raise SessaoInvalida()
        return dados
