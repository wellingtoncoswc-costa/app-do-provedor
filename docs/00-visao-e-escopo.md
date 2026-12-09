# 00 — Visão e Escopo

## 1. Problema

Os assinantes da Vips Fibra dependem do WhatsApp e do atendimento humano para tarefas repetitivas: segunda via de fatura, código Pix, nota fiscal, contrato, troca de senha do Wi-Fi e reclamações de lentidão sem dados objetivos. Isso consome a equipe de atendimento e atrasa os pagamentos.

## 2. Visão do produto

> Para assinantes de provedores regionais que precisam resolver a vida financeira e técnica da conexão sem esperar atendimento, o **Abby Assinante** é um app white-label que reúne faturas com Pix, cartão e recorrência, documentos, teste de velocidade, gestão do Wi-Fi e chat com o provedor. Diferente das centrais genéricas dos ERPs, ele se integra nativamente ao AbbyChat (atendimento com IA) e ao Abby ACS (gestão remota das CPEs).

## 3. Objetivos de negócio e métricas

| ID | Objetivo | Métrica | Meta (proposta, 6 meses após lançamento) |
|---|---|---|---|
| OB-01 | Reduzir atendimentos repetitivos | Conversas de 2ª via / Wi-Fi no AbbyChat | −40% |
| OB-02 | Acelerar o recebimento | % de faturas pagas pelo app (Pix + cartão) | ≥ 30% |
| OB-03 | Aumentar a adimplência | Clientes com recorrência no cartão | ≥ 10% da base |
| OB-04 | Adoção | Assinantes ativos com login no app | ≥ 35% da base (~1.400) |
| OB-05 | Produto Abby | Tenants além da Vips | Arquitetura pronta para o 2º tenant sem fork de código |

> Metas propostas pela Abby; precisam ser validadas pelo responsável pelo escopo.

## 4. Partes interessadas

| Parte | Papel | Interesse |
|---|---|---|
| Abby Systems | Fornecedor, dono do produto, operador LGPD | Produto white-label reutilizável |
| Vips Fibra | Tenant, controlador LGPD | Menos atendimento, mais recebimento |
| Wellington (Gerente Vips) | Aprovador do escopo | Escopo fechado e documentado |
| Assinante | Usuário final | Autonomia, rapidez |
| Atendentes (AbbyChat) | Usuários indiretos | Receber conversas do app com contexto |
| TSMX (SGP) | Sistema externo | API do ERP |
| Gateway de pagamento | Sistema externo | Pix, cartão, recorrência |
| Apple / Google | Lojas | Conformidade com as diretrizes |

## 5. Escopo da v1 (MVP)

| Módulo | Inclui |
|---|---|
| Acesso | Login por CPF/CNPJ + verificação (ver P-01), biometria, seleção de contrato |
| Financeiro | Faturas em aberto e pagas (6 meses), PDF do boleto, linha digitável, Pix copia-e-cola/QR com baixa automática, cartão de crédito avulso e recorrente |
| Documentos | NFCom (PDF/XML), contrato, termo de adesão, termos aditivos (gerados por modelos do SGP); aceite/assinatura eletrônica de termos |
| Conexão | Status online/offline do contrato |
| Teste de velocidade | Teste no celular contra servidor próprio + teste na CPE via TR-069; histórico visível para o suporte |
| Wi-Fi | Ver/alterar SSID e senha (banda única ou dual), ver dispositivos conectados, auditoria; agente de IA no chat para configurações avançadas; CPEs fora do ACS → solicitação via AbbyChat |
| Gestão | Módulo "App do Assinante" dentro do AbbyChat (perfis Admin e Supervisor): avisos de massiva, notificações, consultas, métricas, flags |
| Atendimento | Chat como novo canal do AbbyChat (texto, áudio, imagem, anexo); chamados técnicos passam pelo AbbyChat |
| Notificações | Push: fatura gerada, vencimento, pagamento confirmado, manutenção/massiva, resposta no chat |
| White-label | Marca, cores, textos e integrações configuráveis por tenant |

## 6. Fora de escopo (v1)

| Item | Motivo |
|---|---|
| Declaração anual de quitação e extrato de tráfego | Decisão do provedor (P-17); a API do SGP já oferece |
| Desbloqueio em confiança | Decisão do provedor (resposta 11) |
| Upgrade/mudança de plano | Decisão do provedor (resposta 31) |
| Indicação de amigos e vendas a não clientes | Decisão do provedor (resposta 32) |
| Abertura de OS direto no SGP | Feita via AbbyChat (resposta 29) |
| Diagnóstico de sinal óptico para o cliente | Só status de conexão (resposta 30) |
| Painel administrativo separado | A gestão fica no AbbyChat (ADR-0005) |
| Agente de IA para CPEs fora do ACS | Sem ACS não há como aplicar a configuração; vai para atendimento humano |

## 7. Premissas

- A API do SGP da Vips expõe faturas, PDF, linha digitável, QR Pix, NFCom, documentos de contrato e status de conexão (resposta 9 e 14).
- A baixa do Pix chega ao SGP por webhook do gateway (resposta 10).
- O AbbyChat aceita um novo canal "app" com a mesma fila, IA e transbordo (resposta 25).
- Cerca de 50% das CPEs estão no GenieACS; a maioria é TP-Link XC220-G3 (resposta 20).
- Backend no mesmo servidor do AbbyChat, em contêineres separados (resposta 35).

## 8. Restrições

- **Publicação nas lojas**: por causa da diretriz 4.2.6 da Apple, cada app de tenant é publicado na conta de desenvolvedor **do tenant** (Vips), e a Abby opera como administradora. Ver [ADR-0004](adr/ADR-0004-publicacao-lojas.md).
- Pagamento de serviço físico (internet) fica **fora** do In-App Purchase da Apple; Pix e cartão via gateway são permitidos.
- O app não armazena dados de cartão (PCI DSS): só token do gateway.

## 9. Riscos

| ID | Risco | Prob. | Impacto | Mitigação |
|---|---|---|---|---|
| R-01 | Rejeição na App Store por 4.2.6 | Baixa | Alto | Publicar na conta do tenant (ADR-0004); custos das contas por conta da Vips |
| R-02 | API do SGP não cobre algum dado (ex.: documentos, status) | Média | Alto | Spike técnico de integração antes do desenvolvimento (Sprint 0) |
| R-03 | 50% das CPEs fora do ACS → Wi-Fi indisponível para metade da base | Certa | Médio | Fluxo de solicitação via AbbyChat + plano de migração das CPEs para o ACS |
| R-04 | XC220-G3 não suportar diagnóstico TR-143 (teste na CPE) | Média | Médio | Validar em bancada; degradar para teste só no celular |
| R-05 | Speedtest no celular mede o Wi-Fi e não o link → reclamações infundadas | Alta | Médio | Comparativo celular × CPE e orientação na tela de resultado |
| R-06 | Limites do plano gratuito da API de assinatura | Eliminado | — | Assinatura nativa do SGP (RN-23) |
| R-07 | Login só com CPF expõe dados (CPF não é segredo) | Mitigado | Crítico | OTP obrigatório (RN-01) |
| R-08 | Agente de IA aplica uma configuração errada na CPE (ex.: derruba o Wi-Fi do cliente) | Baixa (*allowlist* só SSID/senha) | Alto | *Allowlist*, confirmação explícita, mesmas validações do BFF, limite de alterações e auditoria (RN-49) |
| R-09 | API do SGP para **cadastro** de cartão exige número e CVV | **Confirmado** | Alto | Avulso pelo Checkout (SAQ A); recorrência só com `payment_token` (P-16) — ver 08 §3 |
| R-10 | Credencial `token`+`app` do SGP vazar (acesso à base inteira) | Baixa | Crítico | Só no BFF, cifrada, rotação periódica, IP de origem restrito no SGP se houver suporte |
| R-11 | Dois gerenciadores de CPE (SGP e GenieACS) mexendo no mesmo equipamento | Baixa | Alto | Abby ACS é o único gerenciador (ADR-0006); o BFF não chama os endpoints de CPE do SGP |
| R-12 | A biblioteca da Efí não funcionar direto no React Native | Média | Médio | Rodar a biblioteca numa WebView isolada dentro do app (o token continua sendo gerado no aparelho) |
