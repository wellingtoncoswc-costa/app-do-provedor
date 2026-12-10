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
import logging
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
MAX_APARELHOS = 5  # RN-06
NOME_APARELHO_MAX = 60
JANELA_ENVIOS = 15 * 60
JANELA_IP = 15 * 60
JANELA_GLOBAL = 60 * 60

log = logging.getLogger(__name__)


class AuthErro(Exception):
    codigo = "ERRO_AUTENTICACAO"
    status = 400
    retry_after: int | None = None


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


class LimiteTentativas(AuthErro):
    codigo = "LIMITE_DE_TENTATIVAS"
    status = 429

    def __init__(self, retry_after: int = JANELA_IP) -> None:
        super().__init__()
        self.retry_after = retry_after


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
class Aparelho:
    familia: str
    dispositivo: str
    nome: str
    criado_em: int
    ultimo_uso: int


@dataclass(frozen=True)
class Tokens:
    access_token: str
    refresh_token: str
    expira_em: int


def _h(valor: str) -> str:
    return hashlib.sha256(valor.encode()).hexdigest()


_DOMINIOS_FALSOS = ("gmail.com", "hotmail.com", "outlook.com", "yahoo.com.br")


def _contatos_falsos(segredo: str, doc: str) -> list[Contato]:
    """RN-02: contatos plausíveis e estáveis (derivados do documento) para CPF sem cadastro."""
    d = hmac.new(segredo.encode(), f"fantasma:{doc}".encode(), hashlib.sha256).digest()
    contatos = [Contato(TipoContato.CELULAR, "".join(str(b % 10) for b in d[1:12]))]
    if d[0] % 2:
        contatos.append(Contato(TipoContato.EMAIL, f"{chr(97 + d[12] % 26)}{d[13]:02x}@{_DOMINIOS_FALSOS[d[14] % 4]}"))
    return contatos


def id_publico_aparelho(familia: str) -> str:
    """Identificador opaco do aparelho para o painel: a família de sessão nunca sai do BFF."""
    return hashlib.sha256(f"admin-aparelho:{familia}".encode()).hexdigest()[:24]


def _nome_aparelho(nome: str) -> str:
    return " ".join(nome.split())[:NOME_APARELHO_MAX] or "Aparelho"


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
        limite_ip_iniciar: int = 300,
        limite_ip_enviar: int = 60,
        limite_global_envios_hora: int = 500,
    ) -> None:
        self.tenant_id = tenant_id
        self.nome_app = nome_app
        self._erp = erp
        self._store = store
        self._sender = sender
        self._secret = jwt_secret
        self._access_ttl = access_ttl
        self._refresh_ttl = refresh_ttl
        self.limite_ip_iniciar = limite_ip_iniciar
        self.limite_ip_enviar = limite_ip_enviar
        self._limite_global = limite_global_envios_hora

    def _k(self, *partes: str) -> str:
        return ":".join(("auth", self.tenant_id, *partes))

    async def limitar_ip(self, escopo: str, ip: str, maximo: int) -> None:
        """Conta uma tentativa do IP (guardado só como hash) e recusa passando de `maximo` por janela."""
        if await self._store.incr(self._k("ip", escopo, _h(ip)), JANELA_IP) > maximo:
            raise LimiteTentativas()

    async def _teto_global(self) -> None:
        """Teto de envios de OTP por tenant/hora (custo e spam). O envio fantasma também conta (indistinguível)."""
        n = await self._store.incr(self._k("global", "envios"), JANELA_GLOBAL)
        if n > self._limite_global:
            if n == self._limite_global + 1:  # avisa uma vez por janela, sem dado pessoal
                log.warning(
                    "Teto de envios de OTP atingido (tenant=%s, limite=%d/h)", self.tenant_id, self._limite_global
                )
            raise LimiteTentativas(JANELA_GLOBAL)

    async def iniciar(self, documento: str) -> tuple[str, list[ContatoOpcao]]:
        doc = normalizar_documento(documento)
        cliente = await self._erp.buscar_cliente(doc)
        fantasma = cliente is None  # RN-02: não revela quem é cliente; o envio e a verificação fingem
        contatos = _contatos_falsos(self._secret, doc) if cliente is None else list(cliente.contatos)
        desafio = secrets.token_urlsafe(24)
        await self._store.set(
            self._k("desafio", desafio),
            json.dumps({"doc": doc, "contatos": [[c.tipo.value, c.valor] for c in contatos], "fantasma": fantasma}),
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
        await self._teto_global()
        tipo, valor = contatos[contato_id]
        codigo = f"{secrets.randbelow(1_000_000):06d}"
        if dados.get("fantasma"):
            # Nada é enviado; o "código" guardado nunca coincide com um de 6 dígitos, mas as tentativas contam.
            await self._store.set(self._k("otp", desafio), _h(desafio + secrets.token_hex(16)), OTP_TTL)
            await self._store.delete(self._k("tentativas", desafio))
            return
        await self._store.set(self._k("otp", desafio), _h(desafio + codigo), OTP_TTL)
        await self._store.delete(self._k("tentativas", desafio))
        await self._sender.enviar(Contato(TipoContato(tipo), valor), codigo, self.nome_app)

    async def verificar(
        self, desafio: str, codigo: str, dispositivo: str, nome_dispositivo: str = "Aparelho"
    ) -> tuple[Tokens, Cliente]:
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
        await self._registrar_aparelho(cliente.documento, dispositivo, _nome_aparelho(nome_dispositivo), familia)
        return await self._emitir(cliente, dispositivo, familia), cliente

    async def _ler_aparelhos(self, doc: str) -> list[dict[str, object]]:
        bruto = await self._store.get(self._k("aparelhos", doc))
        lista: list[dict[str, object]] = json.loads(bruto) if bruto else []
        return lista

    async def _gravar_aparelhos(self, doc: str, lista: list[dict[str, object]]) -> None:
        await self._store.set(self._k("aparelhos", doc), json.dumps(lista), self._refresh_ttl)

    async def _revogar_familia(self, familia: str) -> None:
        """Revoga a família E apaga o refresh dela: o registro guarda o CPF em texto por até 90 dias (minimização)."""
        atual = await self._store.get(self._k("refresh-de", familia))
        if atual:
            await self._store.delete(self._k("refresh", atual))
            await self._store.delete(self._k("refresh-de", familia))
        await self._store.set(self._k("familia-revogada", familia), "1", self._refresh_ttl)

    async def _registrar_aparelho(self, doc: str, dispositivo: str, nome: str, familia: str) -> None:
        """RN-06: o mesmo aparelho reaproveita a vaga; passando de 5, o mais antigo é revogado.

        ponytail: leitura+gravação não atômicas (o KeyValueStore não tem compare-and-set); dois logins
        simultâneos do mesmo documento podem passar de 5 por um instante. Usar script Lua/WATCH no Redis se importar.
        """
        agora = int(time.time())
        lista = await self._ler_aparelhos(doc)
        for a in [a for a in lista if a["dev"] == dispositivo]:
            await self._revogar_familia(str(a["fam"]))
        lista = [a for a in lista if a["dev"] != dispositivo]
        lista.append({"fam": familia, "dev": dispositivo, "nome": nome, "criado_em": agora, "ultimo_uso": agora})
        while len(lista) > MAX_APARELHOS:
            await self._revogar_familia(str(lista.pop(0)["fam"]))
        await self._gravar_aparelhos(doc, lista)

    async def aparelhos(self, doc: str) -> list[Aparelho]:
        return [
            Aparelho(str(a["fam"]), str(a["dev"]), str(a["nome"]), int(str(a["criado_em"])), int(str(a["ultimo_uso"])))
            for a in await self._ler_aparelhos(doc)
        ]

    async def revogar(self, doc: str, familia: str) -> bool:
        """RF-008: revoga um aparelho do próprio documento. False se não for dele."""
        lista = await self._ler_aparelhos(doc)
        restantes = [a for a in lista if a["fam"] != familia]
        if len(restantes) == len(lista):
            return False
        await self._revogar_familia(familia)
        await self._gravar_aparelhos(doc, restantes)
        return True

    async def revogar_por_id_publico(self, doc: str, id_publico: str) -> bool:
        """Painel (T12): revoga um aparelho do documento pelo identificador opaco. False se não for desse documento."""
        for a in await self._ler_aparelhos(doc):
            if id_publico_aparelho(str(a["fam"])) == id_publico:
                return await self.revogar(doc, str(a["fam"]))
        return False

    async def revogar_todos(self, doc: str) -> int:
        """Revoga todos os aparelhos do documento e apaga a lista. Devolve quantos eram."""
        lista = await self._ler_aparelhos(doc)
        for a in lista:
            await self._revogar_familia(str(a["fam"]))
        await self._store.delete(self._k("aparelhos", doc))
        return len(lista)

    async def excluir_dados(self, doc: str) -> int:
        """RF-009 / RN-31: apaga os dados de sessão do app deste documento e desloga todos os aparelhos.

        Não toca nos bloqueios de segurança (bloqueio/tentativas/envios do OTP, RN-01): excluir os dados não pode
        servir para escapar deles. Não afeta o contrato nem o SGP. O histórico do chat fica no AbbyChat como
        registro de atendimento (decisão do controlador). Devolve quantos aparelhos foram removidos.
        """
        total = await self.revogar_todos(doc)
        log.info("Exclusão de dados do app atendida (tenant=%s, aparelhos=%d)", self.tenant_id, total)
        return total

    async def familia_ativa(self, familia: str) -> bool:
        return await self._store.get(self._k("familia-revogada", familia)) is None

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
                "fam": familia,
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
        # índice família -> refresh atual: permite apagar o refresh (que tem o CPF) ao revogar ou excluir os dados
        await self._store.set(self._k("refresh-de", familia), _h(refresh), self._refresh_ttl)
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
        await self._tocar_aparelho(dados["doc"], dados["fam"])
        return await self._emitir(cliente, dispositivo, dados["fam"])

    async def _tocar_aparelho(self, doc: str, familia: str) -> None:
        lista = await self._ler_aparelhos(doc)
        for a in lista:
            if a["fam"] == familia:
                a["ultimo_uso"] = int(time.time())
                await self._gravar_aparelhos(doc, lista)
                return

    def decodificar(self, access: str) -> dict[str, object]:
        try:
            dados: dict[str, object] = jwt.decode(access, self._secret, algorithms=["HS256"])
        except jwt.PyJWTError as exc:
            raise SessaoInvalida() from exc
        if dados.get("typ") != "access":
            raise SessaoInvalida()
        return dados
