# app-do-provedor — Abby Assinante

App white-label (Android/iOS) da Abby Systems para assinantes de provedores de internet. Primeiro tenant: Vips Fibra.

Funcionalidades da v1: faturas com Pix, cartão e recorrência; nota fiscal (NFCom), contrato e termos com assinatura eletrônica; teste de velocidade; status da conexão; gestão do Wi-Fi via Abby ACS; chat integrado ao AbbyChat; notificações push.

Toda a documentação de produto, requisitos, regras de negócio e arquitetura está em [`docs/`](docs/README.md).

| Pasta | Conteúdo |
|---|---|
| [`docs/`](docs/README.md) | Visão, SRS, regras de negócio, arquitetura, ADRs |
| [`design/`](design/README.md) | MVP de telas aprovado, logos e tokens de design |
| [`apps/mobile/`](apps/mobile/README.md) | App React Native + Expo |
| [`services/bff/`](services/bff/README.md) | BFF FastAPI (integra SGP, Abby ACS, AbbyChat) |
| `infra/` | docker-compose de desenvolvimento |

> Status: Sprint 0 — fundação do BFF e do app, login e faturas.
