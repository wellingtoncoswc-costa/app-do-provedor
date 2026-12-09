# 04 — Arquitetura

Modelo C4 (níveis 1 e 2). As decisões estão justificadas nos [ADRs](adr/).

## 1. Contexto (C4 nível 1)

```mermaid
flowchart LR
  A([Assinante]) -->|usa| APP[App Abby Assinante<br/>build por tenant]
  APP -->|HTTPS/WSS| BFF[Abby Assinante BFF]
  BFF --> SGP[(SGP / TSMX<br/>ERP do provedor)]
  BFF --> GW[Gateway de pagamento<br/>Pix · cartão · recorrência]
  BFF --> ACS[Abby ACS<br/>→ GenieACS → CPEs]
  BFF <--> CHAT[AbbyChat<br/>IA + atendentes]
  BFF --> SIGN[API de assinatura<br/>eletrônica]
  BFF --> PUSH[Expo Push → FCM / APNs]
  APP -->|teste| ST[Servidor de speedtest<br/>LibreSpeed no AS do tenant]
  GW -->|webhook| SGP
  GW -->|webhook| BFF
  AT([Atendente / Supervisor / Admin]) --> CHAT
  CHAT -->|API admin + ferramentas do agente| BFF
```

## 2. Contêineres (C4 nível 2)

```mermaid
flowchart TB
  subgraph Mobile
    RN[App React Native + Expo<br/>TypeScript]
  end
  subgraph Servidor["Servidor (mesmo host do AbbyChat, contêineres separados)"]
    NG[Nginx<br/>TLS, rate limit]
    API[BFF FastAPI<br/>REST + WebSocket]
    WK[Workers<br/>Celery/ARQ: push, polling SGP,<br/>recorrência, avisos]
    PG[(PostgreSQL<br/>schema abby_assinante)]
    RD[(Redis<br/>cache, filas, OTP, rate limit)]
    S3[(Object storage<br/>R2/MinIO: anexos, PDFs assinados)]
  end
  RN --> NG --> API
  API --> PG
  API --> RD
  WK --> PG
  WK --> RD
  API --> S3
```

## 3. Stack

| Camada | Tecnologia | ADR |
|---|---|---|
| App | React Native + Expo (SDK atual), TypeScript strict, Expo Router, TanStack Query, Zustand, React Hook Form + Zod, expo-secure-store, expo-local-authentication, expo-notifications | ADR-0001 |
| Build/distribuição | EAS Build + EAS Submit; um perfil por tenant (`app.config.ts` lê `TENANT`); OTA com EAS Update para correções só de JS | ADR-0004 |
| BFF | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic, httpx, arquitetura hexagonal (portas/adaptadores por integração) | ADR-0002 |
| Dados | PostgreSQL (banco próprio; não compartilha tabelas com o AbbyChat), Redis | ADR-0002 |
| Observabilidade | Sentry (app + BFF), logs JSON, Prometheus/Grafana ou Uptime Kuma | — |
| Contrato de API | OpenAPI 3.1 gerado pelo FastAPI; cliente TS gerado (orval/openapi-typescript) | ADR-0002 |

## 4. Multi-tenant

- **App**: um build por tenant. Marca, cores, ícone, bundle id e `tenantId` são definidos na compilação; o código-fonte é único.
- **BFF**: banco único com coluna `tenant_id` em todas as tabelas e filtro obrigatório na camada de repositório (Row-Level Security do Postgres como segunda barreira).
- **Configuração do tenant** (tabela `tenant_config`, segredos cifrados): URL e token do SGP, credenciais do gateway, URL do ACS, tenant no AbbyChat, URL do speedtest, flags de módulos, textos legais.

## 5. Integrações (portas)

| Porta | Adaptador v1 | Operações |
|---|---|---|
| `ErpPort` | SGP (TSMX) | cliente por documento, contratos, faturas, PDF, Pix, NFCom, documentos, status da conexão, baixa |
| `PaymentPort` | **API do SGP** (gateway Efí integrado ao SGP) | Checkout avulso, cadastro de cartão por `payment_token`, recorrência, status. A tokenização Efí roda **no app**, nunca no BFF |
| `CpePort` | **Abby ACS** (GenieACS) — ADR-0006 | ler Wi-Fi, setar SSID/senha, hosts, speedtest na CPE (TR-143), reboot, status da tarefa |
| `ChatPort` | AbbyChat | criar/retomar conversa no canal app, mensagens, mídia, eventos (WebSocket/webhook) |
| `OtpPort` | AbbyChat (WhatsApp) + SMTP (e-mail) | enviar código |
| `SignaturePort` | Assinatura eletrônica nativa do SGP | listar, detalhar (`url_assinatura`), baixar original/assinado, termo de aceite |
| `MaintenancePort` | Módulo de Manutenção do SGP | listar/cadastrar/alterar manutenções; avisos por cliente |
| `PushPort` | Expo Push | enviar notificação |

### 5.1 APIs que o BFF expõe ao AbbyChat (ADR-0005)

| API | Consumidor | Autenticação |
|---|---|---|
| `/admin/*` | Módulo "App do Assinante" no AbbyChat | Token de serviço do AbbyChat + usuário, perfil e permissões do AbbyChat propagados em JWT assinado; o BFF revalida a permissão por endpoint (RN-81) |
| `/agent-tools/*` (`wifi.get`, `wifi.propose`, `wifi.apply` — só SSID e senha —, `cpe.hosts`, `speedtest.history`) | Agente de IA do AbbyChat | Token de serviço + ID da conversa + contrato da sessão do assinante; `wifi.apply` só com uma confirmação válida do assinante |
| Webhooks `/chat/events` | AbbyChat → BFF (mensagens para o app) | HMAC |

Com as portas, um tenant que use outro ERP (IXC, MK, Hubsoft) só precisa de um novo adaptador. É isso que torna o white-label viável.

## 6. Fluxo de confirmação do Pix

```mermaid
sequenceDiagram
  participant App
  participant BFF
  participant SGP
  participant GW as Gateway
  App->>BFF: GET /faturas/{id}/pix
  BFF->>SGP: busca QR/copia-e-cola
  BFF-->>App: QR + código
  App->>BFF: WS subscribe fatura {id}
  Note over GW,SGP: cliente paga no banco
  GW->>SGP: webhook pagamento (baixa)
  alt gateway também notifica a Abby
    GW->>BFF: webhook
  else
    BFF->>SGP: polling a cada 10 s para faturas "em pagamento" (máx. 10 min)
  end
  BFF-->>App: WS fatura paga
  BFF->>App: push "Pagamento confirmado"
```

## 7. Segurança da arquitetura (resumo)
Ver [05](05-seguranca-e-lgpd.md). JWT de acesso de 15 minutos + refresh rotativo de 90 dias vinculado ao aparelho; certificate pinning; segredos dos tenants cifrados (envelope encryption com chave fora do banco).

## 8. Itens a validar no Sprint 0 (spikes)
1. Endpoints da API do SGP para cada operação de `ErpPort` (documentos contratuais, NFCom XML, status da conexão, webhook ou evento de baixa).
2. API do SGP para cartão e recorrência: há **tokenização** (SDK/checkout do gateway) ou ela recebe o número do cartão? Isso define o escopo PCI.
3. Parâmetros TR-098/TR-181 do XC220-G3 para Wi-Fi, hosts e TR-143.
4. API do AbbyChat para um canal novo, sem acoplamento ao WhatsApp.
5. Ferramentas (*tools*) do agente do AbbyChat chamando o BFF, com o fluxo de confirmação no app.
6. Perfis Admin/Supervisor do AbbyChat: como propagar para o BFF.
