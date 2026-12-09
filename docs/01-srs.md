# 01 — Especificação de Requisitos de Software (SRS)

Estrutura baseada na ISO/IEC/IEEE 29148:2018. Cada requisito é atômico, verificável e rastreável (ver [07](07-rastreabilidade.md)).

## 1. Introdução

### 1.1 Propósito
Definir os requisitos do app Abby Assinante (Android/iOS) e do seu backend (BFF) na versão 1.

### 1.2 Escopo do sistema
- **App mobile** (React Native/Expo) por tenant.
- **Abby Assinante BFF** (FastAPI) multi-tenant, que orquestra SGP, gateway de pagamento, Abby ACS, AbbyChat, servidor de speedtest, assinatura eletrônica e push.

### 1.3 Atores
| Ator | Descrição |
|---|---|
| Assinante | Titular do contrato (PF ou PJ) |
| Atendente | Usuário do AbbyChat |
| Administrador do tenant | Configura marca, avisos de manutenção e integrações |
| Sistemas externos | SGP, gateway, GenieACS/Abby ACS, AbbyChat, FCM/APNs, API de assinatura |

## 2. Requisitos Funcionais

### 2.1 Acesso e conta (AUT)

| ID | Requisito | Prior. | RN |
|---|---|---|---|
| RF-001 | O app deve permitir login informando CPF ou CNPJ válido. | M | RN-01, RN-02 |
| RF-002 | O app deve exigir a confirmação de identidade por código de uso único (OTP) enviado a um contato cadastrado no SGP (WhatsApp via AbbyChat ou e-mail via SMTP; não há SMS, ver ADR-0007). | M | RN-01 |
| RF-003 | O app deve permitir habilitar desbloqueio por biometria (Face ID / Touch ID / digital) após o primeiro login. | M | RN-04 |
| RF-004 | Quando o documento tiver mais de um contrato, o app deve permitir escolher o contrato ativo e trocar de contrato sem novo login. | M | RN-05 |
| RF-005 | O app deve bloquear o acesso de documentos que só têm contratos cancelados e exibir mensagem com o canal de contato. | M | RN-03 |
| RF-006 | O app deve exibir um aviso persistente quando o contrato selecionado estiver suspenso, com atalho para pagar. | M | RN-03 |
| RF-007 | O app deve permitir sair (logout) e encerrar a sessão no servidor. | M | — |
| RF-008 | O app deve permitir ao assinante ver e revogar os dispositivos conectados à sua conta. | S | RN-06 |
| RF-009 | O app deve permitir solicitar a exclusão dos dados do app (dispositivos, tokens de push, histórico local), sem afetar o contrato. | M | RN-31 |

### 2.2 Financeiro (FIN)

| ID | Requisito | Prior. | RN |
|---|---|---|---|
| RF-010 | O app deve listar as faturas em aberto e vencidas do contrato selecionado, com valor, vencimento e situação. | M | RN-10 |
| RF-011 | O app deve listar as faturas pagas dos últimos 6 meses, com data e forma de pagamento. | M | RN-11 |
| RF-012 | O app deve permitir visualizar e baixar/compartilhar o PDF do boleto. | M | — |
| RF-013 | O app deve permitir copiar a linha digitável. | M | — |
| RF-014 | O app deve exibir QR Code e Pix copia-e-cola da fatura. | M | RN-12 |
| RF-015 | O app deve atualizar a fatura para "paga" após a confirmação do gateway, sem ação do usuário (push + atualização da tela aberta). | M | RN-13 |
| RF-016 | O app deve permitir pagar uma fatura com cartão de crédito por meio do gateway, sem que os dados do cartão passem pelo BFF. | M | RN-14, RN-15 |
| RF-017 | O app deve permitir cadastrar, trocar e cancelar a cobrança recorrente no cartão para o contrato. | M | RN-16, RN-17 |
| RF-018 | O app deve exibir os cartões salvos de forma mascarada (bandeira + 4 últimos dígitos) e permitir removê-los. | M | RN-15 |

### 2.3 Documentos (DOC)

| ID | Requisito | Prior. | RN |
|---|---|---|---|
| RF-020 | O app deve listar as notas fiscais (NFCom) do contrato e permitir baixar o PDF e o XML. | M | RN-20 |
| RF-021 | O app deve exibir o contrato, o termo de adesão e os termos aditivos gerados pelos modelos do SGP, com visualização e download em PDF. | M | RN-21 |
| RF-022 | O app deve exibir os termos pendentes de aceite/assinatura e permitir que o assinante assine. | M | RN-22, RN-23 |
| RF-023 | Após a assinatura, o app deve disponibilizar o documento assinado e o comprovante de evidências. | M | RN-23 |

### 2.4 Conexão e teste de velocidade (NET)

| ID | Requisito | Prior. | RN |
|---|---|---|---|
| RF-030 | O app deve exibir o status da conexão do contrato (online/offline) e a data/hora da última verificação. | M | RN-30 |
| RF-031 | O app deve executar o teste de velocidade (download, upload, latência, jitter) contra o servidor de teste do tenant. | M | RN-32 |
| RF-032 | O app deve executar, quando a CPE suportar, o teste de velocidade na própria CPE via TR-069 e exibir o comparativo celular × CPE. | S | RN-33 |
| RF-033 | O app deve informar o tipo de rede do celular durante o teste (Wi-Fi 2,4/5 GHz, dados móveis) e orientar o usuário quando o teste não usar a rede do provedor. | M | RN-34 |
| RF-034 | O sistema deve registrar o histórico dos testes por contrato, visível para o assinante e para o atendente no AbbyChat. | M | RN-35 |

### 2.5 Wi-Fi (WIFI)

| ID | Requisito | Prior. | RN |
|---|---|---|---|
| RF-040 | O app deve exibir a configuração atual do Wi-Fi (SSIDs por banda, segurança) lida da CPE via Abby ACS. | M | RN-40 |
| RF-041 | O app deve adaptar o formulário à configuração atual da CPE: SSID único (band steering) ou SSIDs separados de 2,4 e 5 GHz. | M | RN-41 |
| RF-042 | O app deve permitir alterar o SSID e a senha, validando os dados antes de enviar. | M | RN-42, RN-43 |
| RF-043 | O app deve informar o resultado da alteração (aplicada, pendente, falhou) e avisar que os dispositivos serão desconectados. | M | RN-44 |
| RF-044 | O app deve listar os dispositivos conectados (nome, MAC parcialmente mascarado, banda, sinal quando disponível). | S | RN-45 |
| RF-045 | Para CPEs fora do ACS, o app deve oferecer "Solicitar alteração", que abre um atendimento no AbbyChat com o pedido estruturado, **sem trafegar a nova senha em texto no chat**. | M | RN-46 |
| RF-046 | Toda alteração de Wi-Fi deve gerar um registro de auditoria consultável pelo atendente. | M | RN-47 |
| RF-047 | O chat do app deve oferecer um agente de IA capaz de alterar SSID e senha do Wi-Fi e listar os dispositivos conectados (*allowlist*, RN-49), com confirmação explícita do assinante antes de aplicar. | S | RN-49 |
| RF-048 | Quando a operação exigir uma senha nova, o agente deve abrir no app um formulário seguro em vez de pedir a senha no chat. | M | RN-49 |

### 2.6 Atendimento (CHAT)

| ID | Requisito | Prior. | RN |
|---|---|---|---|
| RF-050 | O app deve oferecer um chat em tempo real integrado ao AbbyChat como canal "app", com a mesma IA, fila e transbordo humano. | M | RN-50 |
| RF-051 | O chat deve permitir enviar e receber texto, áudio, imagem e documento. | M | RN-51 |
| RF-052 | O chat deve identificar o assinante e o contrato automaticamente, sem pedir o CPF de novo. | M | RN-52 |
| RF-053 | O chat deve manter o histórico da conversa no app. | M | — |
| RF-054 | O app deve receber push quando houver nova mensagem com o app em segundo plano. | M | — |

### 2.7 Notificações (NOT)

| ID | Requisito | Prior. | RN |
|---|---|---|---|
| RF-060 | O sistema deve enviar push quando uma fatura for gerada. | M | RN-60 |
| RF-061 | O sistema deve enviar push de lembrete de vencimento. | M | RN-61 |
| RF-062 | O sistema deve enviar push de confirmação de pagamento. | M | — |
| RF-063 | O sistema deve enviar push de manutenção programada ou falha massiva para os contratos afetados. | M | RN-62 |
| RF-064 | O app deve ter uma central de notificações com o histórico das mensagens recebidas. | S | — |
| RF-065 | O assinante deve poder desativar categorias não essenciais de notificação. | S | RN-63 |

### 2.8 White-label (WL)

| ID | Requisito | Prior. | RN |
|---|---|---|---|
| RF-070 | Cada tenant deve ter nome, ícone, splash, cores, textos legais e contatos próprios, definidos na compilação (build) do app. | M | RN-70 |
| RF-071 | O BFF deve resolver o tenant pelo identificador do app e nunca permitir acesso a dados de outro tenant. | M | RN-71 |
| RF-072 | Os módulos devem poder ser ligados/desligados por tenant (feature flags), por exemplo cartão, assinatura e Wi-Fi. | M | RN-72 |

### 2.9 Painel de gestão no AbbyChat (ADM)

| ID | Requisito | Prior. | RN |
|---|---|---|---|
| RF-080 | O AbbyChat deve ter um módulo "App do Assinante", acessível pelos perfis Admin e Supervisor, que consome a API administrativa do BFF. | M | RN-80, RN-81 |
| RF-081 | O painel deve permitir cadastrar, editar e encerrar avisos de manutenção/massiva com área afetada e período, disparando o push e o banner. | M | RN-62 |
| RF-082 | O painel deve permitir enviar notificação individual (para um contrato) e em massa (por segmento), com prévia do número de destinatários. | S | RN-83 |
| RF-083 | O painel deve permitir consultar por contrato: sessões/aparelhos ativos, auditoria de Wi-Fi, histórico de testes de velocidade, termos assinados e pendentes. | M | RN-47, RN-35, RN-23 |
| RF-084 | O painel deve permitir a um Admin revogar as sessões de um assinante (ex.: aparelho perdido). | M | RN-81 |
| RF-085 | O painel deve exibir métricas do app: instalações, assinantes ativos, pagamentos por Pix/cartão, recorrências ativas, uso por módulo e avaliação dos testes. | S | — |
| RF-086 | O painel deve permitir a um Admin ligar e desligar módulos (feature flags) e editar textos legais e contatos do tenant. | S | RN-72, RN-84 |
| RF-087 | Toda ação no painel deve ser registrada em log de auditoria consultável pelo Admin. | M | RN-82 |

## 3. Requisitos Não Funcionais

| ID | Categoria (ISO 25010) | Requisito | Critério de aceite |
|---|---|---|---|
| RNF-001 | Compatibilidade | Android 8.0+ (API 26) e iOS 15.1+ | Build e testes passam nos mínimos |
| RNF-002 | Desempenho | Telas que leem dados do SGP abrem em ≤ 2 s (p95) com cache | Medido em APM |
| RNF-003 | Desempenho | Confirmação do Pix chega ao app em ≤ 30 s após o webhook | Teste E2E |
| RNF-004 | Disponibilidade | BFF ≥ 99,5% ao mês | Uptime monitor |
| RNF-005 | Resiliência | Falha do SGP/ACS não derruba o app: exibe o último dado em cache com a data | Teste de caos |
| RNF-006 | Segurança | OWASP MASVS L1 no app e OWASP ASVS L2 no BFF | Checklist + pentest antes do lançamento |
| RNF-007 | Segurança | Tokens no Keychain/Keystore (SecureStore); nada sensível em AsyncStorage ou logs | Revisão de código |
| RNF-008 | Segurança | TLS 1.2+ em todas as comunicações; certificate pinning no BFF | Teste |
| RNF-009 | Privacidade | Conformidade LGPD (ver [05](05-seguranca-e-lgpd.md)) | Checklist LGPD |
| RNF-010 | Escalabilidade | Suportar 10 tenants / 50 mil assinantes sem mudança de arquitetura | Teste de carga com 500 req/s no BFF |
| RNF-011 | Usabilidade | Fluxo "pagar fatura com Pix" em ≤ 3 toques a partir da home | Teste de usabilidade |
| RNF-012 | Acessibilidade | WCAG 2.1 AA: contraste, rótulos de leitor de tela, fonte dinâmica | Auditoria |
| RNF-013 | Observabilidade | Logs estruturados com correlation-id, métricas e crash reporting (Sentry) | Painel ativo |
| RNF-014 | Manutenibilidade | Cobertura de testes ≥ 80% no domínio do BFF e ≥ 60% no app | CI |
| RNF-015 | Idioma | pt-BR na v1, com i18n preparado | Strings externalizadas |
| RNF-016 | Offline | Última lista de faturas e documentos baixados disponíveis offline | Teste em modo avião |
