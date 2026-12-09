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

## T4 — infra de produção do BFF (PR #9) — **no ar em 2026-12-09**
Feito: Nginx + TLS (Let's Encrypt, vence em 09/03/2027), BFF e Redis no projeto `abby-assinante-prod`, OTP por e-mail (SMTP Titan, autenticação validada e e-mail de teste enviado), backup diário do Redis no cron (03:17, retenção de 7 dias). O resto do servidor não foi alterado (conferido por `docker ps`, portas e redes antes/depois).
Falta:
1. **Confirmar que o e-mail de teste chegou** e em qual pasta (caixa de entrada ou spam). Se cair em spam, conferir **SPF e DKIM** de `vipsfibra.com.br` no Titan.
2. **WhatsApp (em andamento):** hoje só quem tem e-mail cadastrado consegue entrar; celular recebe `CANAL_NAO_SUPORTADO`. O BFF já está configurado (`BFF_ABBYCHAT_OTP_URL` e `BFF_ABBYCHAT_OTP_KEY` em `infra/prod.env`; rede dedicada `abby-app-otp` por `infra/docker-compose.otp-whatsapp.yml`). Falta, nesta ordem:
   1. **Mesclar no `main` do AbbyChat os 5 commits que só existem na branch implantada** (`feat/transbordo-wa-web`, depois do PR #104; sem PR). **Implantar o `main` antes disso desfaz correções que estão rodando em produção**, inclusive no frontend.
   2. Aprovar o template de Autenticação no Meta/360dialog.
   3. Pôr `APP_OTP_API_KEY` no `.env` do AbbyChat (mesmo valor de `BFF_ABBYCHAT_OTP_KEY`).
   4. Mesclar telecomia#105 e implantar (`docker compose up -d backend` recria o backend; cria a rede `abby-app-otp`).
   5. Subir o BFF com o override de rede, verificar (401 com chave errada) e fazer um envio real de teste com um número indicado.
3. `HEAD /saude` e `HEAD /pronto` devolvem 405: um monitor de disponibilidade por `HEAD` acharia o BFF fora do ar. Aceitar `HEAD` ou monitorar por `GET`.
4. A URL do BFF em `apps/mobile/tenants/vips-fibra/tenant.json` precisa apontar para `https://api-app.vipsfibra.com.br` (T5).
5. **Decisões:** usar Sentry (precisa de conta e DSN; desligado sem `BFF_SENTRY_DSN`); retenção dos logs do Nginx, que guardam o IP (LGPD).
6. O backup fica na mesma máquina que o Redis: copiar para fora do servidor se a sobrevivência a uma falha do disco importar. O arquivo contém CPF/CNPJ (chaves do Redis): trate como dado pessoal.

## Contas das lojas (T5)
Apple (D-U-N-S) e Google da Vip's Fibra: tarefa do Wellington.

## Fluxo de PRs
- PR #3 (docs do ambiente), #4 (T1 parte A), #5 (T2), #8 (T3) e o da T4 estão abertos e **empilhados** (cada um depende do anterior). Mesclar na ordem #3, #4, #5, #8, T4, trocando a base de cada um para `main` ao mesclar o anterior.
- Enquanto o #3 não for mesclado, o `.gitignore` do `credenciais.md` só existe nele.

## Decisões em aberto
- Versionar ou não a coleção do SGP (`docs/API-SGP/`) num repositório público. Hoje está só local e não rastreada.
- E-mail como canal de OTP e e-mail como contato: quem só tem contato que não seja celular, WhatsApp ou e-mail não consegue entrar (ADR-0007).
