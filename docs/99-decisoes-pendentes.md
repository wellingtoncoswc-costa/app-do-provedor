# 99 — Decisões Pendentes

O escopo só fecha quando os itens **bloqueantes** estiverem resolvidos.

## Em aberto

| ID | Decisão | Por que importa | Recomendação da Abby | Bloqueia |
|---|---|---|---|---|
| P-15 | **Quem gerencia as CPEs: o Gerenciador CPE do SGP ou o GenieACS (Abby ACS)?** | O SGP tem gerenciador TR-069 próprio, com Wi-Fi, dispositivos, speedtest e reboot. Manter dois caminhos para o mesmo equipamento gera conflito e auditoria dividida. | Um único dono por CPE. Se o SGP já gerencia as XC220-G3, usar o SGP na v1 e deixar o Abby ACS para os modelos que o SGP não atende, atrás da mesma porta `CpePort`. | **Sim** (Fase 2) |
| P-16 | Recorrência no cartão sem passar número/CVV | O cadastro de cartão do SGP exige número e CVV; só com `payment_token` a Abby fica fora do escopo PCI. | Qual gateway está no SGP da Vips? Testar o cadastro só com `payment_token`. Se não der, a recorrência é feita pela página do gateway/SGP. | Não (Fase 3) |
| P-13 | Configuração do Central App no SGP | Login por OTP exige "modo CPF/CNPJ" e "Exigir senha = não". | Confirmar se essa configuração afeta a central web do SGP. | **Sim** (Fase 1) |
| P-14 | Termos aditivos no SGP | `Contrato - PDF` não tem um tipo "aditivo". | Confirmar se os aditivos saem como assinatura eletrônica do SGP (tipo do documento). | Não |
| P-09 | Nome do app da Vips nas lojas | Necessário para as contas e a publicação. | "Vips Fibra"; "Abby Assinante" como nome interno do produto. | Não |
| P-10 | Modelo comercial Abby × Vips | Custos: anuidade Apple, D-U-N-S, SMS de OTP, servidor. | Definir no contrato de licença quem paga cada custo. | Não |
| P-11 | Matriz de permissões Admin × Supervisor | Proposta na RN-81. | Aprovar ou ajustar a RN-81. | Não |
| P-12 | Agente de IA: a *allowlist* de operações está certa? | Cada operação a mais aumenta o risco de derrubar o Wi-Fi do cliente. | v1: SSID, senha, modo único/separado, canal, largura de banda, rede de visitantes, reinício (RN-49). | Não |
| P-17 | Incluir declaração anual de quitação e extrato de tráfego? | A API já oferece; a declaração é obrigação legal (Lei 12.007/2009). | Incluir na v1 como C (Could). | Não |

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
| — | Painel de gestão | Dentro do AbbyChat, perfis Admin e Supervisor (ADR-0005) |
