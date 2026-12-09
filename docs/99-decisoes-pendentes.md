# 99 — Decisões Pendentes

O escopo só fecha quando os itens **bloqueantes** estiverem resolvidos.

## Em aberto

| ID | Decisão | Por que importa | Recomendação da Abby | Bloqueia |
|---|---|---|---|---|
| P-04 | Qual "API gratuita" de assinatura | Planos gratuitos costumam limitar documentos/mês e o uso de API. Para ~4.000 assinantes, aditivos em massa estouram o limite. | Aceite eletrônico próprio com evidências (RN-23), juridicamente aceito entre particulares (MP 2.200-2/2001, art. 10, §2º) — **confirmar com advogado**. API externa só para casos que exijam mais. | Não (Fase 3) |
| P-08 | Granularidade dos avisos de massiva | Define o cadastro no painel e a segmentação: cidade, POP, OLT, PON ou CTO? | OLT/PON (dados no SGP); CTO quando houver integração com o Abby Map. | Não |
| P-09 | Nome do app da Vips nas lojas | Necessário para as contas e a publicação. | "Vips Fibra"; "Abby Assinante" como nome interno do produto. | Não |
| P-10 | Modelo comercial Abby × Vips | Custos: anuidade Apple, D-U-N-S, SMS de OTP, servidor. | Definir no contrato de licença quem paga cada custo. | Não |
| P-11 | Matriz de permissões Admin × Supervisor | Proposta na RN-81. | Aprovar ou ajustar a RN-81. | Não |
| P-12 | Agente de IA: a *allowlist* de operações está certa? | Cada operação a mais aumenta o risco de derrubar o Wi-Fi do cliente. | v1: SSID, senha, modo único/separado, canal, largura de banda, rede de visitantes, reinício (RN-49). | Não |

## Resolvidas

| ID | Decisão | Resolução (2026-12-09) |
|---|---|---|
| P-01 | Login | CPF/CNPJ + OTP (RN-01) |
| P-02 | Conta de publicação | Conta do tenant, Abby como administradora (ADR-0004) |
| P-03 | Gateway de cartão/recorrência | Via API do SGP (RN-16) — tokenização a validar no spike (R-09) |
| P-05 | "Agente" da resposta 21 | Agente de IA no chat configura o Wi-Fi (RN-49, ADR-0005) |
| P-06 | Versões mínimas | Android 8.0+ / iOS 15.1+ |
| P-07 | Contrato suspenso | Teste de velocidade bloqueado; o resto liberado (RN-03) |
| — | Painel de gestão | Dentro do AbbyChat, perfis Admin e Supervisor (ADR-0005) |
