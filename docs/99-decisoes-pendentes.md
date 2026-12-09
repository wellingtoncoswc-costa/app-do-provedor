# 99 — Decisões Pendentes

O escopo só fecha quando os itens **bloqueantes** estiverem resolvidos.

## Em aberto

Nenhuma decisão de escopo em aberto (2026-12-09). Itens técnicos a validar estão em [08 §4](08-integracao-sgp.md) (Sprint 0).

## Resolvidas

| ID | Decisão | Resolução (2026-12-09) |
|---|---|---|
| P-01 | Login | CPF/CNPJ + OTP (RN-01) |
| P-02 | Conta de publicação | Conta do tenant, Abby como administradora (ADR-0004) |
| P-03 | Gateway de cartão/recorrência | Via API do SGP (RN-16); avulso por Checkout (RN-14a) |
| P-04 | API de assinatura | Assinatura eletrônica nativa do SGP (RN-23, 08 §2) |
| P-05 | "Agente" da resposta 21 | Agente de IA no chat configura o Wi-Fi (RN-49, ADR-0005) |
| P-06 | Versões mínimas | Android 8.0+ / iOS 15.1+ |
| P-07 | Contrato suspenso | Teste de velocidade bloqueado; o resto liberado (RN-03) |
| P-08 | Avisos de massiva | Módulo de Manutenção do SGP, escopo até CTO (RN-62) |
| P-13 | Central App do SGP | Já opera no modo só CPF/CNPJ, sem senha — compatível com o login OTP |
| P-15 | Gerência das CPEs | **Abby ACS (GenieACS)**; endpoints de CPE do SGP não são usados (ADR-0006) |
| P-09 | Nome nas lojas | **Vip's Fibra Cliente** |
| P-11 | Permissões do painel | As do próprio AbbyChat (RN-81) |
| P-12 | *Allowlist* do agente de IA | Só alterar SSID, alterar senha e listar dispositivos conectados (RN-49) |
| P-10 | Custos (Apple, D-U-N-S, SMS, servidor) | Por conta da **Vips Fibra** |
| P-14 | Termos aditivos | Saem como **assinatura eletrônica do SGP** (RN-21) |
| P-17 | Declaração de quitação e extrato de tráfego | **Fora** da v1 |
| P-16 | Gateway de cartão | **Efí**: `payment_token` gerado no aparelho (biblioteca `payment-token-efi`), recorrente, enviado ao SGP — validar no spike que o SGP aceita o cadastro só com o token (RN-16) |
| — | Painel de gestão | Dentro do AbbyChat, perfis Admin e Supervisor (ADR-0005) |
