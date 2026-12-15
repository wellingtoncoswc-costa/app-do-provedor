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

## Ligar o OTP por WhatsApp (depois do e-mail)

O BFF chega à rota interna do AbbyChat por uma rede Docker **dedicada** (`abby-app-otp`, declarada no `docker-compose.yml` do AbbyChat, `internal: true`, só o backend dele e o BFF). A rota não é alcançável pela internet: o Nginx do AbbyChat não a encaminha. Ordem (cada passo só depois do anterior):

1. **Template de Autenticação aprovado** no Meta/360dialog (texto em `docs/APP_OTP_TEMPLATE.md` do repositório do AbbyChat).
2. **`APP_OTP_API_KEY` no `.env` do AbbyChat**, com o mesmo valor de `BFF_ABBYCHAT_OTP_KEY` do `infra/prod.env`. Copiar sem exibir: `grep '^BFF_ABBYCHAT_OTP_KEY=' infra/prod.env | cut -d= -f2-`.
3. **Implantar o PR do AbbyChat.** ⚠️ O checkout de produção do AbbyChat pode estar à frente do `main` (commits que só existem na branch implantada). Implantar o `main` sem antes mesclar esses commits **desfaz** correções que estão rodando. Conferir com `git log origin/main..HEAD` no checkout do AbbyChat antes de trocar de branch. `docker compose up -d backend` recria o backend (interrupção curta) e cria a rede `abby-app-otp`.
4. **Ligar o BFF à rede** (só agora; sem a rede, o `up` falha avisando):
   `docker compose -p abby-assinante-prod -f infra/docker-compose.prod.yml -f infra/docker-compose.otp-whatsapp.yml up -d`
5. **Verificar sem enviar mensagem:** pelo contêiner do BFF, a rota deve responder `401` com chave errada (e `404` se a chave do AbbyChat estiver vazia). Só então um envio real de teste, com o número indicado pelo Wellington.

## Ligar o chat do app (T6a)

O chat é um canal do AbbyChat (ADR-0003, ADR-0009), **desligado por padrão** nos dois lados. Ordem (cada passo só depois do anterior):

1. **AbbyChat:** mesclar e implantar o PR do canal `app` (ver `docs/APP_CHAT.md` do repositório dele). Guardar uma cópia do `.env` **fora** da pasta do projeto e conferir que ele existe antes do `compose up`. Definir `APP_CHAT_API_KEY`, `APP_CHAT_BFF_URL` (`http://abby-assinante-prod-bff-1:8000`) e `APP_CHAT_BFF_KEY`; `docker compose up -d --no-deps backend`.
2. **Chaves iguais nos dois lados:** `APP_CHAT_API_KEY` (AbbyChat) = `BFF_CHAT_ABBYCHAT_KEY` (BFF); `APP_CHAT_BFF_KEY` (AbbyChat) = `BFF_CHAT_CALLBACK_KEY` (BFF). Gerar com `python3 -c "import secrets; print(secrets.token_urlsafe(48))"` e **colar direto nos arquivos**.
3. **Nginx:** reinstalar `infra/nginx/api-app.conf` (bloqueia `/internal/`, libera o WebSocket e, para a mídia, aceita corpo de até 11 MB **só** em `/v1/chat/anexos`) com `nginx -t` antes do reload. **Reinstalar de novo ao ligar a mídia (T6b)**: sem isso o upload de 5 MB recebe 413 do Nginx.
4. **BFF:** no `infra/prod.env`, `BFF_CHAT_HABILITADO=true`, as três variáveis e `BFF_CHAT_DOCUMENTOS_PILOTO=<o seu CPF>`; `up -d --build --no-deps bff` com o override de rede.
5. **Verificar sem enviar nada:** `curl -X POST https://api-app.vipsfibra.com.br/internal/chat/saida` → **404** (nunca 401/204 pela internet); pelo contêiner do BFF, o AbbyChat responde 401 com chave errada na rota `/internal/app-chat/message`.
6. **Piloto:** testar com o seu CPF (a conversa aparece na fila real dos atendentes e a IA responde, consumindo crédito). Só depois esvaziar a lista para abrir a todos.

## Ligar a gestão de assinantes no painel (T12)

API administrativa interna do BFF, usada só pelo módulo "App do Assinante" do AbbyChat (ADR-0005). **Desligada por padrão:** sem `BFF_ADMIN_KEY` as rotas respondem 404. Ordem:

1. Gerar a chave com `python3 -c "import secrets; print(secrets.token_urlsafe(48))"` e **colar direto** em `BFF_ADMIN_KEY` (`infra/prod.env`) e em `APP_ADMIN_KEY` (`.env` do AbbyChat); os dois valores são iguais. Nunca exibir nem versionar.
2. **AbbyChat:** cópia do `.env` fora da pasta, trava de existência e `docker compose up -d --no-deps backend`.
3. **BFF:** `up -d --build --no-deps bff` com o override de rede. Não precisa reinstalar o Nginx: `/internal/` já devolve 404 pela internet.
4. **Verificar sem criar nada:** `curl -X POST https://api-app.vipsfibra.com.br/internal/admin/aparelhos/consultar` → **404**; pelo contêiner do BFF, chave errada → **401**.
5. Testar no painel com o **seu** CPF (a consulta fica na auditoria).

## Ligar push e lembretes (T11)

Push do chat, lembretes de fatura (gerada, D-3, D0) e central de notificações. **Sem variável nova**: o Expo Push não pede chave. Ordem:

1. **BFF:** `up -d --build --no-deps bff` com o override de rede, guardando a imagem `:anterior`. As rotas `/v1/push/*` e `/v1/notificacoes*` passam a existir; sem aparelho registrado nada é enviado.
2. **Testar o job sem avisar clientes:** registre um token de teste do seu próprio aparelho e rode `docker exec abby-assinante-prod-bff-1 /app/.venv/bin/python -m app.jobs.lembretes`. Na **primeira** execução de cada documento o job só grava a base e não envia "nova fatura"; o log deve mostrar `documentos=N erros=0` e nenhum CPF.
3. **Cron do servidor** (9h e 15h: a segunda execução reenvia o que o Expo recusou na primeira) (instalado em 2026-12-12 no `crontab` do usuário `vipsfibra`; conferir o fuso com `timedatectl`): `0 9,15 * * * /usr/bin/docker exec abby-assinante-prod-bff-1 /app/.venv/bin/python -m app.jobs.lembretes >> /home/vipsfibra/logs/lembretes.log 2>&1`.
3b. **Visita técnica agendada** (a cada 5 min, sem lembretes de horário; o SGP não tem webhook): `*/5 * * * * /usr/bin/docker exec abby-assinante-prod-bff-1 /app/.venv/bin/python -m app.jobs.visitas >> /home/vipsfibra/logs/visitas.log 2>&1`. Avisos de OS e de manutenção saem no mesmo instante em que `notificar` é chamado (sem fila nem agenda); só a *detecção* da OS depende do ciclo.
4. **Android:** exige a credencial FCM no EAS (ver `docs/pendencias.md`, T11). Sem ela o app não obtém token no Android.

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
