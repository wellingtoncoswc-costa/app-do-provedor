# Deploy de produção do BFF

Publica o BFF em `https://api-app.vipsfibra.com.br`, no mesmo servidor do AbbyChat, **sem alterar nada dele**. Este guia não contém IPs, segredos nem detalhes de outros serviços.

**Quem executa cada passo:** 🔑 = precisa de `sudo` (Wellington) · 🤖 = pode ser feito pelo Claude Code, mas **só depois da confirmação do Wellington**, um passo por vez.

## O que é criado (e só isso)

| Item | Nome |
|---|---|
| Projeto Docker Compose | `abby-assinante-prod` (rede, volume e contêineres próprios) |
| BFF | `127.0.0.1:18100` (nunca exposto direto à internet) |
| Redis | só na rede do projeto, sem porta publicada, com AOF e volume `abby-assinante-prod_redis-data` |
| Nginx | um server block novo, `api-app.conf`, e o snippet `abby-assinante-proxy.conf` |
| Certificado | Let's Encrypt, só para `api-app.vipsfibra.com.br` |

Nenhum contêiner, banco, rede, porta ou server block existente é alterado ou reiniciado.

## 0. Pré-requisitos

- [ ] DNS: `api-app.vipsfibra.com.br` (registro A) aponta para o IP público **deste** servidor. Conferir com `dig +short api-app.vipsfibra.com.br @8.8.8.8` e comparar com o IP dos outros subdomínios do servidor.
- [ ] `infra/prod.env` criado a partir de `infra/prod.env.example` (`chmod 600`). **`BFF_JWT_SECRET` novo**, gerado com `python3 -c "import secrets; print(secrets.token_urlsafe(48))"` e colado direto no arquivo. Não reutilize os segredos de desenvolvimento.
- [ ] `services/bff/tenants.json` com a URL e o app do SGP de produção (arquivo local, não versionado).
- [ ] Para o OTP: ver `docs/pendencias.md` (T2). O BFF sobe sem canal de OTP só se `BFF_AMBIENTE=dev`; em produção ele **recusa subir** sem pelo menos um canal (AbbyChat ou SMTP) e sem Redis.
- [ ] Guardar o estado "antes" para provar que nada mudou:
  `docker ps --format '{{.Names}} {{.Image}} {{.Ports}}' | sort > antes_docker.txt` e `ss -tln | awk '{print $4}' | sort > antes_portas.txt`.

## 1. Nginx só na porta 80 (🔑)

Necessário para emitir o certificado.

```
sudo cp infra/nginx/api-app-http.conf /etc/nginx/conf.d/api-app.conf
sudo nginx -t && sudo systemctl reload nginx
```

## 2. Certificado (🔑)

```
sudo certbot certonly --nginx -d api-app.vipsfibra.com.br
```

Conferir a renovação automática: `systemctl list-timers | grep certbot` (ou o cron do certbot já usado pelos outros subdomínios).

## 3. Nginx definitivo (🔑)

```
sudo cp infra/nginx/abby-assinante-proxy.conf /etc/nginx/snippets/abby-assinante-proxy.conf
sudo cp infra/nginx/api-app.conf /etc/nginx/conf.d/api-app.conf     # substitui o do passo 1
sudo nginx -t && sudo systemctl reload nginx
```

`nginx -t` precisa dar "syntax is ok" e "test is successful". Se falhar, **não recarregue**: restaure o `api-app-http.conf` e investigue.

## 4. Subir o BFF e o Redis (🤖 com confirmação)

```
docker compose -p abby-assinante-prod -f infra/docker-compose.prod.yml up -d --build
docker compose -p abby-assinante-prod -f infra/docker-compose.prod.yml ps
```

Os dois serviços devem ficar `healthy`. O BFF só fica `healthy` se o Redis responder (`/pronto`).

## 5. Verificação

```
curl -s http://127.0.0.1:18100/pronto                       # {"status":"ok"}
curl -s https://api-app.vipsfibra.com.br/saude              # {"status":"ok"}
curl -s -o /dev/null -w '%{http_code}\n' https://api-app.vipsfibra.com.br/docs          # 404
curl -s -o /dev/null -w '%{http_code}\n' https://api-app.vipsfibra.com.br/pronto        # 403 (só de dentro do servidor)
curl -sI http://api-app.vipsfibra.com.br/saude | head -1    # 301 para https
```

- Log do BFF em JSON, sem dado pessoal: `docker logs --tail 5 abby-assinante-prod-bff-1`. Cada linha tem `metodo`, `rota` (template), `status`, `ms`, `request_id`. Se aparecer CPF, código ou caminho com ID, **pare e corrija**.
- Log do Nginx sem query string: `tail -3 /var/log/nginx/abby-assinante.access.log`.
- Nada do resto mudou: repetir os dois comandos do passo 0 e comparar com `diff` (a única diferença esperada é o BFF, o Redis e a porta `127.0.0.1:18100`).

## 6. Backup agendado (🤖 ou usuário do deploy)

```
infra/backup-redis.sh                       # teste manual: gera ~/backups/abby-assinante/redis-AAAA-MM-DD_HHMM.rdb
crontab -e                                   # 17 3 * * *  /caminho/do/repositorio/infra/backup-redis.sh
```

O Redis guarda **sessões e a lista de aparelhos** (as chaves contêm CPF/CNPJ). Perdê-lo só desloga os assinantes; não há dado de pagamento. Trate o backup como dado pessoal: diretório `0700`, retenção de 7 dias (`MANTER_DIAS`).

**Restaurar:** `docker compose -p abby-assinante-prod -f infra/docker-compose.prod.yml stop redis`, copiar o `.rdb` para `/data/dump.rdb` do volume (e remover `appendonlydir`), `start redis`.

## Operação

| Tarefa | Comando |
|---|---|
| Logs | `docker logs -f abby-assinante-prod-bff-1` |
| Atualizar | `git pull` e `BFF_VERSAO=$(git rev-parse --short HEAD) docker compose -p abby-assinante-prod -f infra/docker-compose.prod.yml up -d --build bff` |
| Parar | `docker compose -p abby-assinante-prod -f infra/docker-compose.prod.yml stop` |
| Rollback do BFF | `BFF_VERSAO=<sha anterior> docker compose ... up -d bff` (as imagens ficam marcadas pelo SHA) |
| Sentry | opcional; defina `BFF_SENTRY_DSN` no `infra/prod.env` e reinicie o BFF. Corpos, headers, query, usuário, variáveis locais e mensagens de exceção **não** são enviados |

## Desfazer tudo

```
docker compose -p abby-assinante-prod -f infra/docker-compose.prod.yml down            # mantém o volume do Redis
sudo rm /etc/nginx/conf.d/api-app.conf /etc/nginx/snippets/abby-assinante-proxy.conf && sudo nginx -t && sudo systemctl reload nginx
```

Para apagar também as sessões: `docker volume rm abby-assinante-prod_redis-data`.

## Pontos de atenção

- **CGNAT:** os limites por IP são altos e o que protege é o teto global de envios de OTP (`BFF_LIMITE_GLOBAL_ENVIOS_HORA`). Se o teto for atingido, ninguém pede código até a janela de 1 h virar. Ajustar com dados reais.
- **IP real:** o Nginx sobrescreve `X-Real-IP`, e o BFF o usa por `BFF_IP_HEADER=X-Real-IP`. Não exponha a porta `18100` diretamente: sem o Nginx na frente, o cliente forjaria o IP.
- **Rota interna do AbbyChat** (`/internal/app-otp/send`, T2): não deve ficar pública; restringir por IP ao ligar o OTP.
- **Logs do Nginx** guardam o IP do cliente (formato `privado`, sem query nem corpo). Definir a retenção conforme a política de LGPD (`docs/05`).
