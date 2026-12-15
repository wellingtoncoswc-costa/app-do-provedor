"""Adaptador do SGP (TSMX). Ver docs/08-integracao-sgp.md.

Regras de segurança (RN-09):
- `token` + `app` dão acesso à base inteira: ficam só aqui, vindos do ambiente.
- O SGP devolve campos sensíveis em texto puro (senha da central, senha PPPoE, senhas do Wi-Fi).
  O mapeamento só lê campos permitidos; respostas brutas nunca são registradas em log.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.adapters.sgp.html_texto import html_para_texto
from app.domain.documento import formatar_documento
from app.domain.documentos import FORMATOS, TIPOS_CONTRATO, DocumentoBaixado, NotaFiscal, id_da_nota, nota_do_id
from app.domain.models import (
    Cliente,
    CobrancaPix,
    Contato,
    Contrato,
    Fatura,
    OrdemServico,
    SituacaoContrato,
    SituacaoFatura,
    StatusConexao,
    TipoContato,
)
from app.ports.erp import DocumentoIndisponivel, ErpIndisponivel

log = logging.getLogger(__name__)

CAMPOS_SENSIVEIS = frozenset(
    {
        "contratoCentralSenha",
        "servico_senha",
        "servico_wifi_password",
        "servico_wifi_password_5",
        "pppoe_password",
    }
)


MAX_DOCUMENTO = 10 * 1024 * 1024  # PDF de nota ou de contrato
TIMEOUT_DOCUMENTO = 45.0  # o SGP gera o PDF do contrato na hora
PREFIXO_NOTA = "/spublic/notafiscal/"
MIN_TEXTO = 20  # abaixo disso é a página vazia (`window.print()`) de um modelo não cadastrado


def _link_da_nota_permitido(link: object, base: str) -> bool:
    """Anti-SSRF: o link vem do SGP, mas só o mesmo host/esquema e o caminho público das notas são aceitos."""
    if not isinstance(link, str):
        return False
    u, b = urlsplit(link), urlsplit(base)
    return (
        u.scheme == b.scheme
        and u.netloc == b.netloc
        and "@" not in u.netloc
        and u.path.startswith(PREFIXO_NOTA)
        and ".." not in u.path
        and "%" not in u.path
        and "\\" not in u.path
    )


def _cancelada(valor: object) -> bool:
    """O SGP devolve o TEXTO "None" quando a nota não foi cancelada."""
    return str(valor or "").strip().lower() not in ("", "none", "null")


def _situacao_contrato(display: str | None) -> SituacaoContrato:
    texto = (display or "").strip().lower()
    if texto.startswith("ativo") or texto.startswith("reduzido"):
        return SituacaoContrato.ATIVO
    if texto.startswith("suspenso") or texto.startswith("bloqueado"):
        return SituacaoContrato.SUSPENSO
    if texto.startswith("cancelado") or texto.startswith("inativo"):
        return SituacaoContrato.CANCELADO
    return SituacaoContrato.OUTRO


def _data(valor: str | None) -> date | None:
    if not valor:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(valor[:10], fmt).date()
        except ValueError:
            continue
    return None


def _sem_sensiveis(item: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in item.items() if k not in CAMPOS_SENSIVEIS}


class SgpClient:
    def __init__(self, base_url: str, app: str, token: str, http: httpx.AsyncClient | None = None) -> None:
        self._base = base_url.rstrip("/")
        self._auth = {"app": app, "token": token}
        self._http = http or httpx.AsyncClient(timeout=15.0)

    async def _post(self, caminho: str, dados: dict[str, Any]) -> Any:
        try:
            resp = await self._http.post(f"{self._base}{caminho}", data={**self._auth, **dados})
        except httpx.HTTPError as exc:
            raise ErpIndisponivel(f"SGP inacessível em {caminho}") from exc
        if resp.status_code >= 400:
            log.warning("SGP respondeu %s em %s", resp.status_code, caminho)
            raise ErpIndisponivel(f"SGP respondeu {resp.status_code} em {caminho}")
        try:
            return resp.json()
        except ValueError as exc:
            raise ErpIndisponivel(f"Resposta inválida do SGP em {caminho}") from exc

    async def buscar_cliente(self, documento: str) -> Cliente | None:
        corpo = await self._post(
            "/api/ura/consultacliente/",
            {"cpfcnpj": formatar_documento(documento), "tipo_contato": "whatsapp,celular,email"},
        )
        itens = [_sem_sensiveis(c) for c in (corpo or {}).get("contratos") or []]
        if not itens:
            return None
        contratos: list[Contrato] = []
        contatos: dict[tuple[TipoContato, str], Contato] = {}
        for c in itens:
            endereco = ", ".join(
                str(p)
                for p in (
                    c.get("endereco_logradouro"),
                    c.get("endereco_numero"),
                    c.get("endereco_bairro"),
                    c.get("endereco_cidade"),
                )
                if p
            )
            contratos.append(
                Contrato(
                    id=int(c["contratoId"]),
                    situacao=_situacao_contrato(c.get("contratoStatusDisplay")),
                    plano=str(c.get("planointernet") or "").strip(),
                    endereco=endereco or None,
                )
            )
            for tel in c.get("telefones") or []:
                if valor := (tel.get("contato") or "").strip():
                    contatos.setdefault((TipoContato.CELULAR, valor), Contato(TipoContato.CELULAR, valor))
            for email in c.get("emails") or []:
                if valor := (email.get("contato") or "").strip():
                    contatos.setdefault((TipoContato.EMAIL, valor), Contato(TipoContato.EMAIL, valor))
        return Cliente(
            documento=documento,
            nome=str(itens[0].get("razaoSocial") or "").strip(),
            contratos=tuple(contratos),
            contatos=tuple(contatos.values()),
        )

    async def listar_faturas(self, contrato_id: int) -> list[Fatura]:
        corpo = await self._post("/api/central/titulos/", {"contrato": contrato_id, "limit": 250})
        faturas = []
        for f in (corpo or {}).get("faturas") or []:
            statusid = int(f.get("statusid") or 0)
            situacao = {1: SituacaoFatura.ABERTA, 2: SituacaoFatura.PAGA}.get(statusid, SituacaoFatura.CANCELADA)
            vencimento = _data(f.get("vencimento"))
            if vencimento is None:
                continue
            link = f.get("link")
            faturas.append(
                Fatura(
                    id=int(f["id"]),
                    situacao=situacao,
                    valor=Decimal(str(f.get("valor") or 0)),
                    valor_atualizado=Decimal(str(f.get("valorcorrigido") or f.get("valor") or 0)),
                    vencimento=vencimento,
                    pago_em=_data(f.get("data_pagamento")),
                    linha_digitavel=f.get("linhadigitavel") or None,
                    pdf_url=f"{self._base}{link}" if link and link.startswith("/") else link,
                )
            )
        return faturas

    async def gerar_pix(self, contrato_id: int, fatura_id: int) -> CobrancaPix:
        # Rota da URA (token+app): a `/api/central/pagamento/pix/` exige CPF + senha da central (403 com o token).
        # Resposta confirmada em 2026-12-15: {"status", "msg", "pix": <copia e cola>}, sem imagem de QR.
        corpo = await self._post(f"/api/ura/pagamento/pix/{fatura_id}", {"contrato": contrato_id})
        dados = corpo if isinstance(corpo, dict) else {}
        codigo = dados.get("codigopix") or dados.get("pix") or dados.get("copiaecola") or dados.get("emv")
        if not codigo:
            raise ErpIndisponivel("SGP não devolveu o código Pix")
        return CobrancaPix(
            fatura_id=fatura_id,
            copia_e_cola=str(codigo),
            qrcode_imagem=dados.get("qrcode") or dados.get("imagem"),
        )

    async def status_conexao(self, contrato_id: int) -> StatusConexao:
        # Rota da URA (token+app); a `/api/central/verificaacesso/` exige CPF + senha da central (403 com o token).
        # status_all: sem ele o SGP só responde por contratos ativos e reduzidos.
        corpo = await self._post("/api/ura/verificaacesso/", {"contrato": contrato_id, "status_all": 1})
        mensagem = str((corpo or {}).get("msg") or "")
        return StatusConexao(online="online" in mensagem.lower(), mensagem=mensagem)

    async def listar_ordens_agendadas(self, contrato_id: int, a_partir_de: date) -> list[OrdemServico]:
        """Só OS abertas (status 0 do SGP) com visita a partir de `a_partir_de`; as demais nem são lidas."""
        corpo = await self._post(
            "/api/ura/ordemservico/list/",
            {
                "contrato": contrato_id,
                "status": 0,
                "data_agendamento_inicio": a_partir_de.isoformat(),
                "data_agendamento_fim": (a_partir_de + timedelta(days=365)).isoformat(),
            },
        )
        ordens = []
        for o in (corpo or {}).get("ordens_servicos") or []:
            if (agendada := _data(o.get("data_agendamento"))) is not None:
                ordens.append(OrdemServico(id=int(o["id"]), agendada_para=agendada))
        return ordens

    async def _notas_brutas(self, contrato_id: int) -> list[dict[str, Any]]:
        corpo = await self._post("/api/central/notafiscal/list/", {"contrato": contrato_id})
        return [n for n in corpo if isinstance(n, dict)] if isinstance(corpo, list) else []

    async def listar_notas(self, contrato_id: int) -> list[NotaFiscal]:
        notas = []
        for n in await self._notas_brutas(contrato_id):
            emissao = _data(n.get("data_emissao"))
            try:
                numero = int(n["numero"])
            except (KeyError, TypeError, ValueError):
                continue
            if emissao is None:
                continue
            serie = str(n.get("serie") or "").strip()
            notas.append(
                NotaFiscal(
                    id=id_da_nota(serie, numero),
                    numero=numero,
                    serie=serie,
                    emissao=emissao,
                    valor=Decimal(str(n.get("valortotal") or 0)),
                    cancelada=_cancelada(n.get("data_cancela")),
                )
            )
        return notas

    async def _baixar(self, metodo: str, url: str, dados: dict[str, Any] | None = None) -> tuple[int, bytes]:
        """Baixa com teto de bytes, sem seguir redirecionamentos. Estourar o teto vira `DocumentoIndisponivel`."""
        buf = bytearray()
        try:
            async with self._http.stream(
                metodo, url, data=dados, follow_redirects=False, timeout=TIMEOUT_DOCUMENTO
            ) as resp:
                async for pedaco in resp.aiter_bytes():
                    buf += pedaco
                    if len(buf) > MAX_DOCUMENTO:
                        raise DocumentoIndisponivel("documento maior que o limite")
                return resp.status_code, bytes(buf)
        except httpx.HTTPError as exc:
            raise ErpIndisponivel("SGP inacessível ao baixar documento") from exc

    async def baixar_nota(self, contrato_id: int, nota_id: str) -> bytes:
        chave = nota_do_id(nota_id)
        if chave is None:
            raise DocumentoIndisponivel("identificador de nota inválido")
        serie, numero = chave
        link = None
        for n in await self._notas_brutas(contrato_id):
            if str(n.get("serie") or "").strip() == serie and str(n.get("numero")) == str(numero):
                link = n.get("link")
                break
        if not _link_da_nota_permitido(link, self._base):
            raise DocumentoIndisponivel("nota sem link utilizável")
        status, corpo = await self._baixar("GET", str(link))
        if status != 200 or not corpo.startswith(b"%PDF"):
            raise DocumentoIndisponivel("o SGP não devolveu o PDF da nota")
        return corpo

    async def documento_contrato(self, contrato_id: int, tipo: str) -> DocumentoBaixado:
        if tipo not in TIPOS_CONTRATO:
            raise ValueError("tipo de documento fora da lista")
        # O SGP lê o corpo mesmo sendo GET: na query ele responde 404 "[contrato] obrigatório".
        status, corpo = await self._baixar(
            "GET", f"{self._base}/api/contratos/print/{tipo}", {**self._auth, "contrato": contrato_id}
        )
        if status >= 400:
            log.warning("SGP respondeu %s ao imprimir documento do contrato", status)
            raise ErpIndisponivel(f"SGP respondeu {status} ao imprimir documento")
        if corpo.startswith(b"%PDF"):
            return DocumentoBaixado(corpo, "pdf")
        if FORMATOS[tipo] == "pdf":
            raise DocumentoIndisponivel("o SGP não devolveu PDF para este documento")
        texto = html_para_texto(corpo.decode("utf-8", "replace"))
        if len(texto) < MIN_TEXTO:
            raise DocumentoIndisponivel("modelo não cadastrado no SGP")
        return DocumentoBaixado(texto.encode("utf-8"), "texto")
