# Abby Assinante — Documentação do Projeto

App mobile (Android/iOS) white-label da **Abby Systems** para assinantes de provedores de internet (ISP). Primeiro cliente: **Vips Fibra**.

| Campo | Valor |
|---|---|
| Produto | Abby Assinante (nome provisório) |
| Fornecedor | Abby Systems |
| Primeiro tenant | Vips Fibra (~4.000 assinantes) — app nas lojas: **Vip's Fibra Cliente** |
| Responsável pelo escopo (lado provedor) | Wellington Costa de Souza — Gerente |
| Status do documento | v1.0 — escopo fechado em 2026-12-09; validações técnicas no Sprint 0 |
| Data | 2026-12-09 |

## Índice

| # | Documento | Conteúdo |
|---|---|---|
| 00 | [Visão e Escopo](00-visao-e-escopo.md) | Problema, objetivos, partes interessadas, escopo da v1, fora de escopo, riscos |
| 01 | [Especificação de Requisitos (SRS)](01-srs.md) | Requisitos funcionais (RF) e não funcionais (RNF), ISO/IEC/IEEE 29148 |
| 02 | [Regras de Negócio](02-regras-de-negocio.md) | Regras numeradas (RN-xx) rastreáveis aos RF |
| 03 | [Casos de Uso](03-casos-de-uso.md) | Fluxos principais, alternativos e de exceção |
| 04 | [Arquitetura](04-arquitetura.md) | Modelo C4 (contexto, contêineres), integrações, multi-tenant |
| 05 | [Segurança e LGPD](05-seguranca-e-lgpd.md) | Autenticação, ameaças, dados pessoais, papéis LGPD, lojas |
| 06 | [Processo de Desenvolvimento e Qualidade](06-processo-e-qualidade.md) | Git, CI/CD, testes, Definition of Done, versionamento |
| 07 | [Matriz de Rastreabilidade](07-rastreabilidade.md) | RF ↔ RN ↔ UC ↔ testes |
| 08 | [Integração com o SGP](08-integracao-sgp.md) | Autenticação, mapeamento RF → endpoint, cartão/PCI, itens de spike |
| 99 | [Decisões Pendentes](99-decisoes-pendentes.md) | O que ainda bloqueia o fechamento do escopo |
| — | [Glossário](glossario.md) | Termos do domínio |
| — | [Política de privacidade (Vips Fibra)](legal/politica-de-privacidade-vips-fibra.md) | Rascunho da política do app, com campos a preencher antes de publicar |
| — | [ADRs](adr/) | Registros de decisão de arquitetura (formato MADR) |

## Convenções

- **Identificadores**: `RF-xxx` (funcional), `RNF-xxx` (não funcional), `RN-xx` (regra de negócio), `UC-xx` (caso de uso), `ADR-xxxx`, `P-xx` (pendência).
- **Prioridade (MoSCoW)**: `M` Must, `S` Should, `C` Could, `W` Won't (nesta versão).
- **Linguagem normativa**: "deve" = obrigatório; "deveria" = recomendado; "pode" = opcional.
- **Diagramas** em Mermaid, versionados junto com o texto.
- Toda mudança de escopo passa por PR neste diretório, com aprovação do responsável pelo escopo.
- Decisões de arquitetura novas viram um ADR; ADRs aceitos não são editados, são **substituídos** por um novo ADR.
