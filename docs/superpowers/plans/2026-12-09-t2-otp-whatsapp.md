# T2: OTP real por WhatsApp (AbbyChat) e e-mail (SMTP) — Plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** O código de login (RN-01) chega por WhatsApp, enviado pelo AbbyChat com template de autenticação, sem o código ser gravado nem logado em lugar nenhum.

**Architecture:** (A) Rota nova e mínima no AbbyChat que envia o template direto pelo provedor do canal ativo, sem fila. (B) No BFF, `AbbyChatOtpSender` (WhatsApp) e `SmtpOtpSender` (e-mail) atrás do port `OtpSender`, escolhidos por tipo de contato em `RoteadorOtpSender` e ligados pelo container quando configurados. WhatsApp pelo AbbyChat e e-mail por SMTP direto no BFF (stdlib). Não há SMS: os gateways de SMS do SGP são HTTP Genérico.

**Tech Stack:** AbbyChat: FastAPI, SQLAlchemy, pytest. BFF: FastAPI, httpx, respx, pytest, ruff, mypy.

**Regras de segurança:** AbbyChat em produção **não é tocado** (`/var/www/telecomia` monta `.:/app`): trabalho num clone separado, PR no repo `telecomia`, sem deploy. O código nunca vai para log, banco, fila nem mensagem de commit. Envio real só com confirmação do Wellington.

---

## Parte A — AbbyChat (clone separado)

### Task A0: Clone isolado

- [ ] `git clone git@github.com:wellingtoncoswc-costa/telecomia.git /home/vipsfibra/abbychat-otp && cd /home/vipsfibra/abbychat-otp && git checkout -b feat/otp-app-assinante origin/main`
- [ ] Ambiente de teste: seguir o `pytest.ini`/`CLAUDE.md` do repo (`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` se necessário). Confirmar que um teste existente roda: `.venv/bin/python -m pytest app/tests/test_wa_web_inbound_auth.py -q`.

### Task A1: Botão de código no `send_template`

**Files:** Modify `app/services/providers/dialog360_provider.py` (`send_template`); Test `app/tests/test_app_otp.py` (novo).

Templates de **Autenticação** exigem o componente `button` com o código. Mudança aditiva: parâmetro opcional, quem já chama não muda.

- [ ] **Step 1: Teste que falha.**

```python
import pytest
from app.services.providers.dialog360_provider import Dialog360Provider


@pytest.mark.asyncio
async def test_send_template_com_botao_de_codigo():
    capturado = {}

    class P(Dialog360Provider):
        async def _post(self, caminho, payload):
            capturado.update(payload)

    p = P("k", "https://x", "")
    await p.send_template("5573999991234", "otp", "pt_BR", parameters=["123456"], button_params=["123456"])
    comps = capturado["template"]["components"]
    assert {"type": "body", "parameters": [{"type": "text", "text": "123456"}]} in comps
    assert {"type": "button", "sub_type": "url", "index": "0", "parameters": [{"type": "text", "text": "123456"}]} in comps
```

- [ ] **Step 2:** `.venv/bin/python -m pytest app/tests/test_app_otp.py -q` → FAIL (`unexpected keyword 'button_params'`). Se o construtor/`_post` do provider tiver outra assinatura, ajustar o teste para o que o código real exige, sem mudar o comportamento testado.
- [ ] **Step 3: Implementar.** Na assinatura acrescentar `button_params: Optional[List[str]] = None`; depois do bloco `if parameters:` acrescentar:

```python
        if button_params:
            components.append({
                "type": "button",
                "sub_type": "url",
                "index": "0",
                "parameters": [{"type": "text", "text": p} for p in button_params],
            })
```

- [ ] **Step 4:** teste passa. Conferir que o `send_template` do provider Meta (se existir e for outra classe) continua compatível: `grep -n "def send_template" -r app/services`. Se houver override, repetir a mudança aditiva nele.
- [ ] **Step 5:** `git add -A app && git commit -m "feat(whatsapp): botão de código no send_template (template de autenticação)"`

### Task A2: Configuração

**Files:** Modify `app/core/config.py` (antes de `class Config`).

- [ ] Acrescentar:

```python
    # OTP do app do assinante (Abby Assinante). Vazio = rota /internal/app-otp desligada.
    APP_OTP_API_KEY: str = ""
    APP_OTP_TEMPLATE: str = "codigo_app_assinante"
    APP_OTP_TEMPLATE_LANG: str = "pt_BR"
```

- [ ] Commit: `feat(config): variáveis do OTP do app do assinante`

### Task A3: Rota `POST /internal/app-otp/send`

**Files:** Create `app/routes/app_otp_routes.py`; Modify `app/main.py` (import + `app.include_router(app_otp_router)` junto dos outros); Test `app/tests/test_app_otp.py`.

- [ ] **Step 1: Testes que falham** (acrescentar ao arquivo de teste):

```python
import logging
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import HTTPException

from app.routes import app_otp_routes as r
from app.services.whatsapp_provider import SendResult

CFG = SimpleNamespace(settings=SimpleNamespace(APP_OTP_API_KEY="chave", APP_OTP_TEMPLATE="otp", APP_OTP_TEMPLATE_LANG="pt_BR"))


def _db(cfg=object()):
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = cfg
    return db


async def _chama(body, chave="chave", ok=True, db=None, settings=CFG.settings):
    provider = MagicMock()
    provider.send_template = AsyncMock(return_value=SendResult(ok=ok))
    with patch.object(r, "settings", settings), patch.object(r, "has_credentials", return_value=True), \
         patch.object(r, "build_provider", return_value=provider):
        out = await r.enviar(r.OtpIn(**body), chave, db or _db())
    return out, provider


@pytest.mark.asyncio
async def test_envia_template_com_codigo_no_corpo_e_no_botao():
    out, provider = await _chama({"to": "5573999991234", "code": "123456"})
    assert out == {"ok": True}
    kw = provider.send_template.call_args
    assert kw.args[:3] == ("5573999991234", "otp", "pt_BR")
    assert kw.kwargs == {"parameters": ["123456"], "button_params": ["123456"]}


@pytest.mark.asyncio
@pytest.mark.parametrize("chave", [None, "", "errada", "chav", "chave "])
async def test_chave_invalida_401(chave):
    with pytest.raises(HTTPException) as e:
        await _chama({"to": "5573999991234", "code": "123456"}, chave=chave)
    assert e.value.status_code == 401


@pytest.mark.asyncio
async def test_rota_desligada_sem_chave_configurada_404():
    with pytest.raises(HTTPException) as e:
        await _chama({"to": "5573999991234", "code": "123456"}, settings=SimpleNamespace(APP_OTP_API_KEY=""))
    assert e.value.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("to", ["73999991234", "5573", "abc"])
async def test_telefone_invalido_422(to):
    with pytest.raises(HTTPException) as e:
        await _chama({"to": to, "code": "123456"})
    assert e.value.status_code == 422


def test_codigo_precisa_ter_6_digitos():
    with pytest.raises(Exception):
        r.OtpIn(to="5573999991234", code="12345a")


@pytest.mark.asyncio
async def test_falha_do_provedor_502_e_codigo_fora_do_log(caplog):
    caplog.set_level(logging.DEBUG)
    with pytest.raises(HTTPException) as e:
        await _chama({"to": "5573999991234", "code": "987654"}, ok=False)
    assert e.value.status_code == 502
    assert "987654" not in caplog.text and "5573999991234" not in caplog.text
```

- [ ] **Step 2:** `.venv/bin/python -m pytest app/tests/test_app_otp.py -q` → FAIL (`ModuleNotFoundError: app.routes.app_otp_routes`).
- [ ] **Step 3: Implementar** `app/routes/app_otp_routes.py`:

```python
"""
app/routes/app_otp_routes.py
OTP de login do app do assinante (Abby Assinante).

POST /internal/app-otp/send — chamado só pelo BFF do app, autenticado por X-App-Key.
Envia o template de autenticação direto pelo canal WhatsApp ativo, SEM fila: o código
nunca é gravado em banco/fila nem escrito em log (só os 4 últimos dígitos do telefone).
Desligada enquanto APP_OTP_API_KEY estiver vazia.
"""

import logging
import re
import secrets
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.dependencies.db import get_db
from app.models.whatsapp_channel_settings import WhatsAppChannelSettings
from app.services.providers.dialog360_provider import build_provider, has_credentials

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/internal/app-otp", tags=["app-otp"])


class OtpIn(BaseModel):
    to: str
    code: str = Field(pattern=r"^\d{6}$")


@router.post("/send", summary="Enviar OTP do app do assinante por WhatsApp")
async def enviar(
    body: OtpIn,
    x_app_key: Optional[str] = Header(None, alias="X-App-Key"),
    db: Session = Depends(get_db),
) -> dict:
    esperada = settings.APP_OTP_API_KEY
    if not esperada:
        raise HTTPException(404, "Não encontrado")
    if not secrets.compare_digest((x_app_key or "").encode(), esperada.encode()):
        raise HTTPException(401, "Chave inválida")

    phone = re.sub(r"\D", "", body.to)
    if not (phone.startswith("55") and 12 <= len(phone) <= 13):
        raise HTTPException(422, "Número inválido. Use: 55 + DDD + número")

    cfg = db.query(WhatsAppChannelSettings).filter(WhatsAppChannelSettings.is_active == True).first()  # noqa: E712
    if not cfg or not has_credentials(cfg):
        raise HTTPException(503, "Canal WhatsApp não configurado")

    result = await build_provider(cfg).send_template(
        phone,
        settings.APP_OTP_TEMPLATE,
        settings.APP_OTP_TEMPLATE_LANG,
        parameters=[body.code],
        button_params=[body.code],
    )
    if not result.ok:
        logger.warning("[AppOTP] falha no envio para ...%s", phone[-4:])
        raise HTTPException(502, "Falha ao enviar o código")
    logger.info("[AppOTP] enviado para ...%s", phone[-4:])
    return {"ok": True}
```

  Em `app/main.py`: `from app.routes.app_otp_routes import router as app_otp_router` e `app.include_router(app_otp_router)` ao lado dos demais.
- [ ] **Step 4:** testes passam; rodar também a suíte vizinha (`.venv/bin/python -m pytest app/tests -q -x` ou o subconjunto que o repo usa) para garantir que nada quebrou.
- [ ] **Step 5:** `git add -A app && git commit -m "feat(app-otp): rota interna de OTP do app do assinante, sem fila e sem gravar o código"`

### Task A4: Template sugerido e PR

**Files:** Create `docs/APP_OTP_TEMPLATE.md`.

- [ ] Documento com: nome sugerido `codigo_app_assinante`, idioma `pt_BR`, categoria **Authentication**, corpo padrão do Meta (`{{1}} é seu código de verificação.`), recomendação de segurança ligada, validade 10 min, botão **Copiar código**; as variáveis `APP_OTP_API_KEY` (gerar com `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`), `APP_OTP_TEMPLATE` e `APP_OTP_TEMPLATE_LANG`; e a observação de que a rota fica desligada até a chave ser definida.
- [ ] `git push -u origin feat/otp-app-assinante` e `gh pr create --repo wellingtoncoswc-costa/telecomia --base main` (descrição + rodapé padrão). **Sem deploy.**

---

## Parte B — BFF (repo `app-do-provedor`, branch `feat/t2-otp-whatsapp` a partir da `main` com o PR #4 mesclado, ou da `fix/t1-sgp-formato-real`)

### Task B1: Exceções no port

**Files:** Modify `services/bff/app/ports/otp.py`.

- [ ] Acrescentar:

```python
class CanalNaoSuportado(Exception):
    """O canal do contato não tem envio de OTP (ex.: e-mail)."""


class OtpIndisponivel(Exception):
    """Falha ao entregar o código (serviço de envio fora do ar ou recusou)."""
```

### Task B2: `AbbyChatOtpSender`

**Files:** Create `services/bff/app/adapters/otp/abbychat_sender.py`; Test `services/bff/tests/test_abbychat_sender.py`.

- [ ] **Step 1: Testes que falham.**

```python
import httpx
import pytest
import respx

from app.adapters.otp.abbychat_sender import AbbyChatOtpSender
from app.domain.models import Contato, TipoContato
from app.ports.otp import CanalNaoSuportado, OtpIndisponivel

URL = "https://abbychat.exemplo/internal/app-otp/send"


@pytest.fixture
def sender() -> AbbyChatOtpSender:
    return AbbyChatOtpSender(URL, "chave-secreta", httpx.AsyncClient())


@respx.mock
async def test_RN01_envia_telefone_com_55_e_chave_no_header(sender: AbbyChatOtpSender) -> None:
    rota = respx.post(URL).mock(return_value=httpx.Response(200, json={"ok": True}))
    await sender.enviar(Contato(TipoContato.CELULAR, "(73) 99999-1234"), "123456", "Vip's")
    req = rota.calls[0].request
    assert req.headers["X-App-Key"] == "chave-secreta"
    assert req.content == b'{"to":"5573999991234","code":"123456"}'


@respx.mock
async def test_numero_ja_com_55_nao_duplica(sender: AbbyChatOtpSender) -> None:
    rota = respx.post(URL).mock(return_value=httpx.Response(200, json={"ok": True}))
    await sender.enviar(Contato(TipoContato.WHATSAPP, "+55 73 99999-1234"), "123456", "x")
    assert b'"to":"5573999991234"' in rota.calls[0].request.content


async def test_email_nao_suportado(sender: AbbyChatOtpSender) -> None:
    with pytest.raises(CanalNaoSuportado):
        await sender.enviar(Contato(TipoContato.EMAIL, "a@b.com"), "123456", "x")


@respx.mock
@pytest.mark.parametrize("status", [401, 422, 502, 503])
async def test_erro_do_abbychat_vira_otp_indisponivel_sem_vazar_codigo(sender: AbbyChatOtpSender, status: int) -> None:
    respx.post(URL).mock(return_value=httpx.Response(status, json={"detail": "x"}))
    with pytest.raises(OtpIndisponivel) as e:
        await sender.enviar(Contato(TipoContato.CELULAR, "73999991234"), "654321", "x")
    assert "654321" not in str(e.value)


@respx.mock
async def test_rede_fora_vira_otp_indisponivel(sender: AbbyChatOtpSender) -> None:
    respx.post(URL).mock(side_effect=httpx.ConnectError("x"))
    with pytest.raises(OtpIndisponivel):
        await sender.enviar(Contato(TipoContato.CELULAR, "73999991234"), "654321", "x")
```

- [ ] **Step 2:** `uv run pytest tests/test_abbychat_sender.py -q` → FAIL (módulo inexistente). Conferir o nome dos campos de `Contato` em `app/domain/models.py` (o plano assume `tipo` e `valor`); ajustar se forem outros.
- [ ] **Step 3: Implementar.**

```python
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
```

  O JSON do `httpx` sai compacto? Se o teste de corpo exato falhar por espaços, comparar com `json.loads(req.content) == {...}` em vez de bytes.
- [ ] **Step 4:** `uv run pytest -q && uv run ruff check && uv run ruff format --check && uv run mypy app`.
- [ ] **Step 5:** commit `feat(bff): AbbyChatOtpSender (RN-01, WhatsApp)`.

### Task B2b: `SmtpOtpSender` e roteador por tipo de contato

**Files:** Create `services/bff/app/adapters/otp/smtp_sender.py` e `services/bff/app/adapters/otp/roteador.py`; Test `services/bff/tests/test_smtp_sender.py`.

- [ ] **Step 1: Testes que falham.**

```python
from email.message import EmailMessage
from unittest.mock import MagicMock, patch

import pytest

from app.adapters.otp.roteador import RoteadorOtpSender
from app.adapters.otp.smtp_sender import SmtpOtpSender
from app.domain.models import Contato, TipoContato
from app.ports.otp import CanalNaoSuportado, OtpIndisponivel


def _sender() -> SmtpOtpSender:
    return SmtpOtpSender("smtp.exemplo", 587, "usuario", "senha-secreta", "Vip's Fibra <nao-responda@exemplo.com>")


async def test_RN01_envia_email_com_codigo_no_corpo_via_starttls() -> None:
    with patch("app.adapters.otp.smtp_sender.smtplib.SMTP") as smtp:
        servidor = smtp.return_value.__enter__.return_value
        await _sender().enviar(Contato(TipoContato.EMAIL, "maria@exemplo.com"), "123456", "Vip's Fibra Cliente")
    smtp.assert_called_once_with("smtp.exemplo", 587, timeout=10)
    servidor.starttls.assert_called_once()
    servidor.login.assert_called_once_with("usuario", "senha-secreta")
    msg: EmailMessage = servidor.send_message.call_args.args[0]
    assert msg["To"] == "maria@exemplo.com" and "123456" in msg.get_content()
    assert "123456" not in msg["Subject"]


async def test_telefone_nao_suportado_no_smtp() -> None:
    with pytest.raises(CanalNaoSuportado):
        await _sender().enviar(Contato(TipoContato.CELULAR, "73999991234"), "123456", "x")


async def test_falha_smtp_vira_otp_indisponivel_sem_vazar_codigo_nem_senha() -> None:
    with patch("app.adapters.otp.smtp_sender.smtplib.SMTP", side_effect=OSError("boom")):
        with pytest.raises(OtpIndisponivel) as e:
            await _sender().enviar(Contato(TipoContato.EMAIL, "maria@exemplo.com"), "654321", "x")
    assert "654321" not in str(e.value) and "senha-secreta" not in str(e.value)


async def test_roteador_escolhe_o_canal_pelo_tipo() -> None:
    zap, mail = MagicMock(), MagicMock()
    for s in (zap, mail):
        s.enviar = MagicMock(side_effect=lambda *a: _ok())
    r = RoteadorOtpSender(whatsapp=zap, email=mail)
    await r.enviar(Contato(TipoContato.CELULAR, "73999991234"), "1", "x")
    await r.enviar(Contato(TipoContato.EMAIL, "a@b.com"), "1", "x")
    assert zap.enviar.call_count == 1 and mail.enviar.call_count == 1


async def _ok() -> None:
    return None


async def test_roteador_sem_canal_configurado_recusa() -> None:
    r = RoteadorOtpSender(whatsapp=None, email=None)
    with pytest.raises(CanalNaoSuportado):
        await r.enviar(Contato(TipoContato.EMAIL, "a@b.com"), "1", "x")
```

- [ ] **Step 2:** `uv run pytest tests/test_smtp_sender.py -q` → FAIL (módulos inexistentes).
- [ ] **Step 3: Implementar.**

```python
# app/adapters/otp/smtp_sender.py
from __future__ import annotations

import asyncio
import smtplib
from email.message import EmailMessage

from app.domain.models import Contato, TipoContato
from app.ports.otp import CanalNaoSuportado, OtpIndisponivel


class SmtpOtpSender:
    """Envia o OTP por e-mail via SMTP + STARTTLS (stdlib). O código só vai no corpo; nunca em log ou exceção."""

    def __init__(self, host: str, porta: int, usuario: str, senha: str, remetente: str) -> None:
        self._host, self._porta, self._usuario, self._senha, self._remetente = host, porta, usuario, senha, remetente

    def _enviar_sync(self, destino: str, codigo: str, nome_app: str) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = self._remetente, destino, f"Seu código de acesso — {nome_app}"
        msg.set_content(f"Seu código de acesso é {codigo}. Ele vale por 10 minutos. Se não foi você, ignore esta mensagem.")
        with smtplib.SMTP(self._host, self._porta, timeout=10) as servidor:
            servidor.starttls()
            servidor.login(self._usuario, self._senha)
            servidor.send_message(msg)

    async def enviar(self, contato: Contato, codigo: str, nome_app: str) -> None:
        if contato.tipo is not TipoContato.EMAIL:
            raise CanalNaoSuportado(contato.tipo.value)
        try:
            await asyncio.to_thread(self._enviar_sync, contato.valor, codigo, nome_app)
        except (OSError, smtplib.SMTPException) as exc:
            raise OtpIndisponivel(f"SMTP falhou ({type(exc).__name__})") from None
```

```python
# app/adapters/otp/roteador.py
from __future__ import annotations

from app.domain.models import Contato, TipoContato
from app.ports.otp import CanalNaoSuportado, OtpSender


class RoteadorOtpSender:
    """Escolhe o canal pelo tipo do contato: telefone → WhatsApp (AbbyChat); e-mail → SMTP."""

    def __init__(self, whatsapp: OtpSender | None, email: OtpSender | None) -> None:
        self._whatsapp, self._email = whatsapp, email

    async def enviar(self, contato: Contato, codigo: str, nome_app: str) -> None:
        canal = self._email if contato.tipo is TipoContato.EMAIL else self._whatsapp
        if canal is None:
            raise CanalNaoSuportado(contato.tipo.value)
        await canal.enviar(contato, codigo, nome_app)
```

  `raise ... from None` evita que a mensagem original do `smtplib` (que pode conter o endereço do servidor/usuário) vá junto na exceção.
- [ ] **Step 4:** `uv run pytest -q && uv run ruff check && uv run ruff format --check && uv run mypy app`.
- [ ] **Step 5:** commit `feat(bff): SmtpOtpSender e roteador de OTP por tipo de contato (RN-01)`.

### Task B3: Ligar no container e na API

**Files:** Modify `app/config.py` (Settings), `app/container.py`, `app/api/routes.py` (`enviar_codigo`), `.env.example`; Test `tests/test_container_otp.py` e `tests/test_api_auth.py`.

- [ ] **Step 1: Testes que falham.**

```python
# tests/test_container_otp.py
import pytest

from app.adapters.otp.roteador import RoteadorOtpSender
from app.config import Settings
from app.container import Container


def _settings(**kw) -> Settings:
    return Settings(jwt_secret="x" * 32, **kw)


def test_usa_roteador_quando_algum_canal_esta_configurado_mesmo_em_producao() -> None:
    s = _settings(ambiente="prod", abbychat_otp_url="https://a/b", abbychat_otp_key="k")
    assert isinstance(Container.montar(s, {})._sender, RoteadorOtpSender)


def test_so_smtp_configurado_tambem_monta_o_roteador() -> None:
    s = _settings(ambiente="prod", smtp_host="h", smtp_user="u", smtp_password="p", smtp_from="f@x")
    assert isinstance(Container.montar(s, {})._sender, RoteadorOtpSender)


def test_producao_sem_nenhum_canal_falha() -> None:
    with pytest.raises(RuntimeError):
        Container.montar(_settings(ambiente="prod"), {})
```

  Ajustar o nome do atributo (`_sender`) ao que o `Container` realmente expõe; se não expuser, expor um atributo `sender` no `Container` (mudança mínima) e testar por ele. Em `tests/test_api_auth.py`, acrescentar um teste com um `OtpSender` falso que levanta `CanalNaoSuportado` → `POST /v1/auth/enviar-codigo` devolve 422 `{"codigo": "CANAL_NAO_SUPORTADO"}`; e um que levanta `OtpIndisponivel` → 502 `{"codigo": "OTP_INDISPONIVEL"}` (seguir o estilo dos testes vizinhos desse arquivo).
- [ ] **Step 2:** ver falhar.
- [ ] **Step 3: Implementar.** `Settings`: `abbychat_otp_url`, `abbychat_otp_key`, `smtp_host`, `smtp_user`, `smtp_password`, `smtp_from` (todos `str | None = None`) e `smtp_port: int = 587`. `Container.montar`, no bloco `if sender is None:`:

```python
            whatsapp = (
                AbbyChatOtpSender(settings.abbychat_otp_url, settings.abbychat_otp_key)
                if settings.abbychat_otp_url and settings.abbychat_otp_key
                else None
            )
            email = (
                SmtpOtpSender(settings.smtp_host, settings.smtp_port, settings.smtp_user, settings.smtp_password, settings.smtp_from)
                if settings.smtp_host and settings.smtp_user and settings.smtp_password and settings.smtp_from
                else None
            )
            if whatsapp or email:
                sender = RoteadorOtpSender(whatsapp, email)
            elif settings.ambiente != "dev":
                raise RuntimeError("Fora de dev é obrigatório ao menos um canal de OTP (AbbyChat ou SMTP)")
            else:
                sender = DevOtpSender()
```

  (com os imports de `AbbyChatOtpSender`, `SmtpOtpSender` e `RoteadorOtpSender`). Em `routes.enviar_codigo`, junto dos `except` existentes:

```python
    except CanalNaoSuportado as exc:
        raise HTTPException(422, detail={"codigo": "CANAL_NAO_SUPORTADO"}) from exc
    except OtpIndisponivel as exc:
        raise HTTPException(502, detail={"codigo": "OTP_INDISPONIVEL"}) from exc
```

  `.env.example`: acrescentar `BFF_ABBYCHAT_OTP_URL=`, `BFF_ABBYCHAT_OTP_KEY=`, `BFF_SMTP_HOST=`, `BFF_SMTP_PORT=587`, `BFF_SMTP_USER=`, `BFF_SMTP_PASSWORD=`, `BFF_SMTP_FROM=`.
- [ ] **Step 4:** `uv run pytest -q && uv run ruff check && uv run ruff format --check && uv run mypy app`.
- [ ] **Step 5:** commit `feat(bff): ligar AbbyChatOtpSender ao container e tratar falhas de envio`.

### Task B4: Documentação, revisão e PR

- [ ] `docs/08-integracao-sgp.md` §2: na linha RF-002, marcar que o SMS do SGP **não é viável**: os 4 gateways de SMS do SGP são `HTTP Genérico` (ganchos para outros sistemas), não há provedor de SMS real. OTP v1 = WhatsApp (AbbyChat) + e-mail (SMTP). Em `docs/07-rastreabilidade.md`, ligar RF-002/RN-01 aos testes novos. Registrar a decisão num ADR curto (`docs/adr/0007-otp-por-whatsapp-via-rota-interna-do-abbychat.md`): por que não usar `/sgp/disparos` (grava o código em texto puro na fila, sem limpeza) por que não há SMS, e por que o e-mail vai por SMTP direto no BFF (o AbbyChat e o SGP não têm envio de e-mail).
- [ ] Verificação: `uv run pytest -q`, `ruff check`, `ruff format --check`, `mypy app`; guardar as saídas.
- [ ] `superpowers:requesting-code-review` com foco em segredos, código fora de log/banco e RN-01.
- [ ] PR no `app-do-provedor`.

### Task B5: Teste de ponta a ponta (só com confirmação do Wellington)

Depende de: PR do AbbyChat mesclado e **implantado por você**, `APP_OTP_API_KEY` definida, template aprovado no Meta, o BFF com `BFF_ABBYCHAT_OTP_URL`/`BFF_ABBYCHAT_OTP_KEY` e, para e-mail, uma conta SMTP com as variáveis `BFF_SMTP_*` (você preenche no `.env`). Então: `POST /v1/auth/iniciar` + `POST /v1/auth/enviar-codigo` com o número e o e-mail de teste que você indicar, **só depois do seu "pode enviar"**. Eu não vejo o código; você confirma que chegou.

**Pronto quando:** testes dos dois repos verdes; PRs abertos; nenhuma ocorrência do código em log, banco ou diff; o fluxo real validado por você.
