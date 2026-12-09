# Ambiente de desenvolvimento no servidor

Ambiente de **desenvolvimento e testes**. Não é o deploy de produção (tarefa T4).

## Componentes

| Item | Onde | Observação |
|---|---|---|
| Código | pasta do usuário de desenvolvimento | clone de `app-do-provedor` |
| BFF | `services/bff`, `127.0.0.1:8100` | nunca exposto direto à internet |
| Redis do app | contêiner `abby-assinante-redis`, `127.0.0.1:6380` | rede `abby-assinante-net`, volume `abby-assinante-redis-data`, AOF ligado |
| App mobile | roda no celular do desenvolvedor | no servidor só `typecheck`, `lint` e `jest` |

Ferramentas usadas: `uv`, Python 3.12, Node 22, Docker. Nada novo foi instalado.

## Configuração do BFF

```
cd services/bff
uv sync
cp .env.example .env && chmod 600 .env
cp tenants.example.json tenants.json
```

- Preencher no `.env`: `BFF_JWT_SECRET` (gerar com `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`), `SGP_TOKEN_VIPS_FIBRA` e `BFF_REDIS_URL=redis://127.0.0.1:6380/0`.
- Preencher em `tenants.json`: `sgp_base_url` e `sgp_app`.
- `.env` e `tenants.json` estão no `.gitignore`. Nunca versionar.
- O token do SGP é lido de `os.environ`, não do `.env` (que só alimenta as variáveis `BFF_*`). Por isso o start usa `--env-file`.

## Start / stop

```
# Redis do app (uma vez)
docker network create abby-assinante-net
docker run -d --name abby-assinante-redis --network abby-assinante-net \
  -p 127.0.0.1:6380:6379 -v abby-assinante-redis-data:/data \
  --restart unless-stopped redis:7.4-alpine redis-server --appendonly yes

# BFF
cd services/bff
uv run --env-file .env uvicorn app.main:criar_app --factory --host 127.0.0.1 --port 8100

# Parar o Redis
docker stop abby-assinante-redis
```

## Verificação

```
cd services/bff && uv run pytest && uv run ruff check && uv run mypy app
curl http://127.0.0.1:8100/saude
cd apps/mobile && npm ci && npm run typecheck && npm run lint && npm test
```

## Isolamento

O app usa nome, rede, volume e porta próprios. Não reutiliza Redis, banco, Nginx nem redes de outros serviços do host.
