# T1 (parte A): adaptador SGP no formato real — Plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Corrigir o 500 do login com dados reais do SGP (contatos como objetos), mapear os status reais dos contratos, conferir o formato das faturas e fazer o token do SGP vir do `.env`.

**Architecture:** Mudanças pontuais em `SgpClient.buscar_cliente`, `_situacao_contrato` e `carregar_tenants`. Testes primeiro, com respostas fictícias no formato real. Nenhuma resposta bruta do SGP entra no repositório.

**Tech Stack:** Python 3.12, FastAPI, httpx, respx, pytest, ruff, mypy, uv.

**Regras:** RF-001, RF-002 (localizar cliente e contatos), RF-004/005/006 (contratos e situação), RN-09 (campos sensíveis). Branch `fix/t1-sgp-formato-real`. Todos os comandos rodam em `services/bff`.

---

### Task 0: Branch

- [ ] **Step 1:** `cd /home/vipsfibra/app-do-provedor && git checkout main && git pull -q && git checkout -b fix/t1-sgp-formato-real`

### Task 1: Contatos no formato real (`{contato, tipoContato, ...}`)

**Files:**
- Modify: `app/adapters/sgp/client.py` (loop de contatos em `buscar_cliente`)
- Test: `tests/test_sgp_client.py` (fixture `CONSULTA` e teste novo)

- [ ] **Step 1: Atualizar a fixture e escrever o teste que falha.** Em `CONSULTA`, trocar `"telefones": ["(73) 99999-1234"]` (dois contratos) por `"telefones": [{"id": 1, "tipoContato": "celular", "contato": "(73) 99999-1234", "inscricoes": []}]` e `"emails": ["maria@exemplo.com"]` por `"emails": [{"id": 2, "tipoContato": "email", "contato": "maria@exemplo.com", "inscricoes": []}]`. Acrescentar ao final do arquivo:

```python
@respx.mock
async def test_RF002_contato_sem_valor_e_ignorado(sgp: SgpClient) -> None:
    corpo = {"contratos": [{"contratoId": 1, "contratoStatusDisplay": "Ativo", "telefones": [{"id": 9, "contato": ""}, {"id": 8}], "emails": []}]}
    respx.post(f"{BASE}/api/ura/consultacliente/").mock(return_value=httpx.Response(200, json=corpo))
    cliente = await sgp.buscar_cliente("52998224725")
    assert cliente is not None and cliente.contatos == ()
```

- [ ] **Step 2: Ver falhar.** `uv run pytest tests/test_sgp_client.py -q` → FAIL (`TypeError: unhashable type: 'dict'`).

- [ ] **Step 3: Implementar.** Em `client.py`, substituir os dois loops de contatos por:

```python
            for tel in c.get("telefones") or []:
                if valor := (tel.get("contato") or "").strip():
                    contatos.setdefault((TipoContato.CELULAR, valor), Contato(TipoContato.CELULAR, valor))
            for email in c.get("emails") or []:
                if valor := (email.get("contato") or "").strip():
                    contatos.setdefault((TipoContato.EMAIL, valor), Contato(TipoContato.EMAIL, valor))
```

- [ ] **Step 4: Ver passar.** `uv run pytest -q` → todos passam. `uv run ruff check && uv run ruff format --check && uv run mypy app`.

- [ ] **Step 5: Commit.** `git add -A services/bff && git commit -m "fix(bff): ler contatos do SGP no formato real (RF-001, RF-002)"`

### Task 2: Status reais dos contratos

**Files:**
- Modify: `app/adapters/sgp/client.py:_situacao_contrato`
- Test: `tests/test_sgp_client.py`

- [ ] **Step 1: Levantar os valores reais (sem registrar dados pessoais).** O script lê o token do ambiente e imprime **somente** os pares distintos de status:

```bash
set -a && . ./.env && set +a && python3 -I - <<'EOF'
import json, os, urllib.parse, urllib.request
t = json.load(open("tenants.json"))["vips-fibra"]
d = urllib.parse.urlencode({"app": t["sgp_app"], "token": os.environ["SGP_TOKEN_VIPS_FIBRA"], "cpfcnpj": "333.641.780-54"}).encode()
b = json.load(urllib.request.urlopen(t["sgp_base_url"].rstrip("/") + "/api/ura/consultacliente/", d, timeout=15))
print(sorted({(c.get("contratoStatus"), c.get("contratoStatusDisplay")) for c in b.get("contratos") or []}, key=str))
EOF
```

Resultado esperado: lista de tuplas `(código, texto)`. Registrar no relatório só essa lista.

- [ ] **Step 2: Teste parametrizado que falha para valores não mapeados.** Para cada texto observado, uma linha. Base mínima (já existente no código) mais os observados no Step 1:

```python
import pytest
from app.adapters.sgp.client import _situacao_contrato
from app.domain.models import SituacaoContrato


@pytest.mark.parametrize(
    ("display", "esperado"),
    [
        (" Ativo ", SituacaoContrato.ATIVO),
        (" Suspenso ", SituacaoContrato.SUSPENSO),
        ("Cancelado", SituacaoContrato.CANCELADO),
        (None, SituacaoContrato.OUTRO),
        # + uma linha por texto novo observado no Step 1, com o status esperado
    ],
)
def test_RF005_situacao_do_contrato(display, esperado) -> None:
    assert _situacao_contrato(display) == esperado
```

- [ ] **Step 3:** `uv run pytest tests/test_sgp_client.py -q`. Se algum valor observado cair em `OUTRO` indevidamente, ajustar `_situacao_contrato` (prefixos, sem ampliar além do observado) e repetir até passar.

- [ ] **Step 4:** `uv run ruff check && uv run mypy app`. Commit: `git commit -am "test(bff): mapear status reais dos contratos do SGP (RF-005)"`

### Task 3: Formato de `Fatura – Listar`

**Files:** `app/adapters/sgp/client.py:listar_faturas` e `tests/test_sgp_client.py` (só se divergir).

- [ ] **Step 1: Levantar chaves e tipos (sem valores).** Pegar um `contratoId` do Task 2 e rodar:

```bash
set -a && . ./.env && set +a && python3 -I - <<'EOF'
import json, os, urllib.parse, urllib.request
t = json.load(open("tenants.json"))["vips-fibra"]
base = t["sgp_base_url"].rstrip("/")
def post(p, **k):
    d = urllib.parse.urlencode({"app": t["sgp_app"], "token": os.environ["SGP_TOKEN_VIPS_FIBRA"], **k}).encode()
    return json.load(urllib.request.urlopen(base + p, d, timeout=15))
c = post("/api/ura/consultacliente/", cpfcnpj="333.641.780-54")["contratos"][0]["contratoId"]
f = (post("/api/central/titulos/", contrato=c, limit=5).get("faturas") or [])
print({k: type(v).__name__ for k, v in (f[0] if f else {}).items() if k in ("id","statusid","valor","valorcorrigido","vencimento","data_pagamento","linhadigitavel","link")})
print(sorted({x.get("statusid") for x in f}, key=str))
EOF
```

- [ ] **Step 2:** Comparar com o que `listar_faturas` lê (`id`, `statusid`, `valor`, `valorcorrigido`, `vencimento`, `data_pagamento`, `linhadigitavel`, `link`). Se as chaves existirem, nenhuma mudança e nenhum commit. Se divergirem, escrever o teste com o formato observado (valores fictícios), ver falhar, corrigir o mínimo, ver passar e commitar `fix(bff): ler faturas do SGP no formato real (RF-010)`.

### Task 4: Token do SGP vindo do `.env`

**Files:**
- Modify: `app/config.py:carregar_tenants`, `app/main.py:14`
- Test: `tests/test_config.py` (novo)

- [ ] **Step 1: Teste que falha.** Criar `tests/test_config.py`:

```python
import json

import pytest

from app.config import carregar_tenants


def _arquivo(tmp_path):
    p = tmp_path / "tenants.json"
    p.write_text(json.dumps({"t": {"nome_app": "X", "sgp_base_url": "https://sgp", "sgp_app": "a", "sgp_token_env": "TOK"}}))
    return p


def test_token_do_sgp_vem_do_mapeamento_informado(tmp_path) -> None:
    assert carregar_tenants(_arquivo(tmp_path), {"TOK": "abc"})["t"].sgp_token == "abc"


def test_token_ausente_falha_sem_expor_valor(tmp_path) -> None:
    with pytest.raises(RuntimeError, match="TOK"):
        carregar_tenants(_arquivo(tmp_path), {})
```

- [ ] **Step 2:** `uv run pytest tests/test_config.py -q` → FAIL (`TypeError` por argumento extra).

- [ ] **Step 3: Implementar.** Em `config.py`: `from collections.abc import Mapping`; assinatura `def carregar_tenants(caminho: Path, env: Mapping[str, str] | None = None)`; dentro, `env = os.environ if env is None else env` e `token = env.get(var)`. Em `main.py`, importar `os` e `from dotenv import dotenv_values` e chamar `carregar_tenants(settings.tenants_file, {**dotenv_values(".env"), **os.environ})`. (`python-dotenv` já é dependência do `pydantic-settings`.)

- [ ] **Step 4:** `uv run pytest -q && uv run ruff check && uv run ruff format --check && uv run mypy app` → tudo verde. Commit: `git commit -am "fix(bff): carregar token do SGP também do .env"`.

### Task 5: Verificação real

- [ ] **Step 1:** Subir o BFF **sem** `--env-file`: `nohup uv run uvicorn app.main:criar_app --factory --host 127.0.0.1 --port 8100 >/tmp/claude-1000/bff.log 2>&1 &`.
- [ ] **Step 2:** `curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8100/v1/auth/iniciar -H 'X-Tenant: vips-fibra' -H 'Content-Type: application/json' -d '{"documento":"333.641.780-54"}'` → esperado `200`. Não registrar o corpo.
- [ ] **Step 3:** Parar o BFF (`kill` do PID salvo) e apagar `/tmp/claude-1000/bff.log`.

### Task 6: Documentação e PR

**Files:** `docs/08-integracao-sgp.md` §4, `docs/07-rastreabilidade.md`, `docs/ambiente-servidor.md` (remover a ressalva do `--env-file`, se o PR #3 já estiver mesclado).

- [ ] **Step 1:** Em `docs/08` §4, marcar o item 2 com os status observados (e o que ficou sem observar), o item 1 permanece aberto (decisão: parte B), itens 3, 4 e 7 permanecem abertos. Acrescentar uma nota: contatos do `URA › Cliente – Consultar` vêm como `{id, tipoContato, contato, inscricoes}`.
- [ ] **Step 2:** Em `docs/07-rastreabilidade.md`, ligar RF-001/002/005 aos novos testes.
- [ ] **Step 3: Verificação final.** `uv run pytest -q`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy app`; guardar as saídas.
- [ ] **Step 4: Revisão.** Rodar `superpowers:requesting-code-review` com foco em segredos, dados pessoais em logs e RN-09.
- [ ] **Step 5: PR.** `git push -u origin fix/t1-sgp-formato-real` e `gh pr create --base main` com descrição e o rodapé padrão. Incluir `docs/superpowers/plans/2026-12-09-t1-sgp-formato-real.md` no commit só se o Wellington quiser o plano no repositório.

**Pronto quando:** testes, ruff e mypy verdes; `POST /v1/auth/iniciar` devolve 200 com o CPF de teste; nenhum dado de cliente no diff.
