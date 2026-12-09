# Abby Assinante — BFF

API própria do app (FastAPI, arquitetura hexagonal). O app **nunca** fala direto com o SGP. Ver `docs/04-arquitetura.md` e `docs/08-integracao-sgp.md`.

## Rodar localmente

```bash
cp .env.example .env            # preencha o token do SGP de homologação
cp tenants.example.json tenants.json
uv sync
uv run uvicorn app.main:criar_app --factory --reload
```

Documentação interativa: http://localhost:8000/docs

## Qualidade

```bash
uv run pytest          # testes (nomes citam as regras: test_RN01_..., test_RN09_...)
uv run ruff check .    # lint
uv run mypy app        # tipos (strict)
```

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `app/domain` | Modelos e regras puras (CPF/CNPJ, contrato, fatura) |
| `app/ports` | Interfaces: `ErpPort`, `OtpSender`, `KeyValueStore` |
| `app/adapters` | SGP, Redis/memória, envio de OTP |
| `app/services` | Casos de uso: login (OTP + JWT), faturas |
| `app/api` | Rotas HTTP `/v1`, autorização por tenant e por contrato |

## Endpoints (v1)

| Método | Rota | Regra |
|---|---|---|
| POST | `/v1/auth/iniciar` | RN-01, RN-02 |
| POST | `/v1/auth/enviar-codigo` | RN-01 (máx. 3 envios / 15 min) |
| POST | `/v1/auth/verificar` | RN-01, RN-03 |
| POST | `/v1/auth/renovar` | Refresh rotativo, preso ao aparelho |
| GET | `/v1/contratos` | RN-03 |
| GET | `/v1/contratos/{id}/faturas?situacao=abertas\|pagas` | RN-09, RN-11 |
| POST | `/v1/contratos/{id}/faturas/{fid}/pix` | RF-014 |
| GET | `/v1/contratos/{id}/conexao` | RF-030 |

Todas exigem o cabeçalho `X-Tenant` (ex.: `vips-fibra`).
