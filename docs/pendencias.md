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

## T3 — aparelhos e login (PR empilhado sobre o #5)
1. **Design da tela de aparelhos conectados à conta (RF-008).** Não existe: a tela 12 do design ("Dispositivos conectados") é do RF-044 (Wi-Fi). Depois do design: tela no app e o app enviar `nome_dispositivo` no login (o BFF já aceita).
2. **Limite por IP atrás de CGNAT.** Se a Vip's usa CGNAT, vários assinantes compartilham o IP e 20 `iniciar` a cada 15 min pode ser pouco. Os valores são constantes em `app/services/auth.py`; ajustar com dados reais.
3. **`BFF_IP_HEADER` no Nginx (T4):** configurar o Nginx para sobrescrever `X-Real-IP` com o IP real e definir `BFF_IP_HEADER=X-Real-IP`. Sem isso, o limite vale por IP do proxy.
4. Captcha invisível: só se houver abuso depois da resposta neutra e do limite por IP.

## Contas das lojas (T5)
Apple (D-U-N-S) e Google da Vip's Fibra: tarefa do Wellington.

## Fluxo de PRs
- PR #3 (docs do ambiente), #4 (T1 parte A), #5 (T2) e o da T3 estão abertos e **empilhados** (cada um depende do anterior). Mesclar na ordem #3, #4, #5, T3, trocando a base de cada um para `main` ao mesclar o anterior.
- Enquanto o #3 não for mesclado, o `.gitignore` do `credenciais.md` só existe nele.

## Decisões em aberto
- Versionar ou não a coleção do SGP (`docs/API-SGP/`) num repositório público. Hoje está só local e não rastreada.
- E-mail como canal de OTP e e-mail como contato: quem só tem contato que não seja celular, WhatsApp ou e-mail não consegue entrar (ADR-0007).
