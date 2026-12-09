# ADR-0002 — BFF em FastAPI com arquitetura hexagonal

- **Status**: Aceito
- **Data**: 2026-12-09

## Contexto
O app integra SGP, gateway, ACS, AbbyChat, assinatura e push. Expor esses sistemas direto ao app vazaria credenciais e acoplaria o app a cada ERP. O produto é white-label e vai atender outros ERPs no futuro.

## Decisão
Um **BFF próprio** em FastAPI, multi-tenant, com **portas e adaptadores** por integração (ver [04 §5](../04-arquitetura.md)). Banco PostgreSQL próprio, Redis para cache e filas. Roda no mesmo servidor do AbbyChat, em contêineres e banco separados. O app nunca fala diretamente com o SGP.

## Consequências
- (+) Credenciais dos tenants ficam só no servidor.
- (+) Novo ERP = novo adaptador, sem mudança no app.
- (+) Mesma stack do AbbyChat (operação e conhecimento).
- (−) Mais um serviço para operar; mesmo host do AbbyChat = falha compartilhada. Mitigação: limites de recursos por contêiner e plano para separar o host quando houver o 2º tenant.
