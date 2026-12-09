# Pendências em aberto

Itens que dependem de decisão ou ação do Wellington e que não bloqueiam o desenvolvimento. Atualizar a cada PR; remover o que for resolvido.

## T1 — Spike do SGP (parte B)
Ações com efeito no SGP de **produção** (não há homologação). Fazer com fatura/contrato/cartão de teste definidos por ele, caso a caso.

| # | Item | O que falta |
|---|---|---|
| 1 | Formato de `Fatura – Gerar PIX` | Uma fatura aberta de teste (já existe) e a confirmação para gerar o Pix. Ajustar `SgpClient.gerar_pix` e os testes. |
| 3 | `Cartão de Crédito - Cadastrar` só com `payment_token` | Gateway Efí e um cartão de teste; token gerado no aparelho. |
| 4 | Tempo da baixa do Pix em `Fatura – Listar` | Pagar um Pix real de valor baixo e cronometrar. Define o intervalo do polling. |
| 7 | Limite de requisições (*rate limit*) do SGP | Teste de carga controlado em horário de baixa; risco para o SGP que atende os assinantes. |
| — | Status não observados | `contratoStatus` suspenso, reduzido e cancelado; `statusid` de fatura cancelada. Só foram vistos "Ativo", "Gerado" (1) e "Pago" (2). |

## T2 — OTP por WhatsApp e e-mail (PRs app-do-provedor#5 e telecomia#105)
1. Criar e submeter o template de **Autenticação** no 360dialog/Meta (texto em `docs/APP_OTP_TEMPLATE.md` do PR do AbbyChat).
2. Mesclar e **implantar** telecomia#105 e definir `APP_OTP_API_KEY` no backend do AbbyChat.
3. Conta SMTP para o remetente, com **SPF e DKIM** do domínio (senão o e-mail cai em spam).
4. Preencher `BFF_ABBYCHAT_OTP_URL/KEY` e `BFF_SMTP_*` no `.env` do BFF (valores só no `.env`, nunca no repositório).
5. Teste ponta a ponta: número e e-mail de teste e um "pode enviar".
6. SMTP: só STARTTLS (porta 587). SSL direto (465) não é suportado; se o provedor exigir, ampliar o `SmtpOtpSender`.
7. A rota interna do AbbyChat não deve ficar exposta publicamente sem restrição de IP.

## T3 — aparelhos e login (PR #8)
1. **Testar a tela de aparelhos num celular.** O app só foi validado por `typecheck`, `lint`, `jest` e bundle do Android; ninguém viu a tela rodando. Conferir o fluxo (listar, remover outro, sair do atual) e o visual contra a tela 15 do design.
2. **Ajustar os limites com dados reais.** A Vip's usa CGNAT, então os limites por IP são altos (300 `iniciar`, 60 `enviar-codigo` por 15 min) e o que protege é o **teto global de 500 envios de OTP por hora** por tenant. São palpites: confirmar o volume real de logins. Se o teto for atingido, **ninguém** pede código até a janela virar. Variáveis: `BFF_LIMITE_IP_INICIAR`, `BFF_LIMITE_IP_ENVIAR`, `BFF_LIMITE_GLOBAL_ENVIOS_HORA`.
3. **`BFF_IP_HEADER` no Nginx (T4):** o Nginx deve sobrescrever `X-Real-IP` com o IP real e o BFF usar `BFF_IP_HEADER=X-Real-IP`. Sem isso o limite vale por IP do proxy.
4. Captcha invisível: só se houver abuso depois da resposta neutra e dos limites.
5. A tela de aparelhos reaproveita o padrão visual da tela 12 (a tela 15 só tem a linha de entrada); se o design quiser outra aparência, ajustar.

## T4 — infra de produção do BFF (PR empilhado sobre o #8)
Nada foi aplicado no servidor. Falta, nesta ordem (detalhes em `docs/deploy-producao.md`):
1. **Wellington:** criar `infra/prod.env` com um `BFF_JWT_SECRET` **novo** (não reutilizar o de desenvolvimento) e definir pelo menos um canal de OTP; sem isso o BFF de produção recusa subir.
2. **Wellington (sudo):** Nginx só na porta 80, `certbot certonly --nginx -d api-app.vipsfibra.com.br`, depois o Nginx definitivo (`nginx -t` antes do reload).
3. **Claude, com confirmação:** `docker compose -p abby-assinante-prod ... up -d --build`, verificação e comparação do `docker ps`/portas antes e depois.
4. **Backup:** agendar `infra/backup-redis.sh` no cron e testar a restauração.
5. **Decisões:** usar Sentry (precisa de conta e DSN; fica desligado sem `BFF_SENTRY_DSN`); retenção dos logs do Nginx, que guardam o IP (LGPD).
6. A URL do BFF em `apps/mobile/tenants/vips-fibra/tenant.json` precisa apontar para `https://api-app.vipsfibra.com.br` (T5).
7. Limitações: o `nginx -t` foi validado só com configuração temporária (sintaxe), a imagem foi só construída (nunca executada) e o compose foi só validado.

## Contas das lojas (T5)
Apple (D-U-N-S) e Google da Vip's Fibra: tarefa do Wellington.

## Fluxo de PRs
- PR #3 (docs do ambiente), #4 (T1 parte A), #5 (T2), #8 (T3) e o da T4 estão abertos e **empilhados** (cada um depende do anterior). Mesclar na ordem #3, #4, #5, #8, T4, trocando a base de cada um para `main` ao mesclar o anterior.
- Enquanto o #3 não for mesclado, o `.gitignore` do `credenciais.md` só existe nele.

## Decisões em aberto
- Versionar ou não a coleção do SGP (`docs/API-SGP/`) num repositório público. Hoje está só local e não rastreada.
- E-mail como canal de OTP e e-mail como contato: quem só tem contato que não seja celular, WhatsApp ou e-mail não consegue entrar (ADR-0007).
