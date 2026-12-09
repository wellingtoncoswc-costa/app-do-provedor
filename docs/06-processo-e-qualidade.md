# 06 — Processo de Desenvolvimento e Qualidade

## 1. Repositórios
Monorepo (pnpm workspaces + uv para Python):
```
abby-assinante/
  apps/mobile/            # React Native + Expo
  services/bff/           # FastAPI
  packages/api-client/    # cliente TS gerado do OpenAPI
  packages/tenants/       # assets e config por tenant (vips-fibra/, ...)
  docs/                   # esta documentação
  infra/                  # docker-compose, nginx, CI
```

## 2. Fluxo de trabalho
- **Trunk-based**: branch curta → PR → `main`. Releases por tag `vX.Y.Z` (SemVer).
- **Conventional Commits** (`feat:`, `fix:`, `docs:`...) com changelog gerado automaticamente.
- PR exige: CI verde, 1 revisão (humana ou revisão assistida + humano), referência ao RF/RN no título ou na descrição.
- Mudança de regra de negócio → atualizar o [02](02-regras-de-negocio.md) **no mesmo PR**.

## 3. Pipeline de CI/CD

| Etapa | App | BFF |
|---|---|---|
| Lint/format | ESLint + Prettier, `tsc --noEmit` | Ruff, mypy strict |
| Testes | Jest + React Native Testing Library | pytest (unitários + integração com Testcontainers) |
| Contrato | OpenAPI diff (quebra de contrato bloqueia o PR) | idem |
| Segurança | Semgrep, audit de dependências, gitleaks | idem |
| E2E | Maestro (fluxos UC-01, 03, 07, 08) em emulador | — |
| Build | EAS Build por tenant (preview/production) | Imagem Docker |
| Deploy | EAS Submit → TestFlight / Internal testing | Staging automático; produção por tag |

## 4. Estratégia de testes

| Nível | O quê | Meta |
|---|---|---|
| Unitário | Regras de negócio (RN-xx) no domínio do BFF; hooks e utilitários no app | ≥ 80% no domínio do BFF |
| Integração | Adaptadores (SGP, gateway, ACS, AbbyChat) contra mocks gravados (VCR) e sandbox | Todas as portas |
| Contrato | OpenAPI app ↔ BFF | 100% dos endpoints |
| E2E | Fluxos críticos no Maestro | UC-01, 03, 04, 07, 08 |
| Manual/exploratório | Bancada com XC220-G3 e outra CPE; Pix real de R$ 0,01 no sandbox | Antes de cada release |
| Aceite | Critérios de aceite por RF (Gherkin no PR) | Aprovação do responsável pelo escopo |

Cada regra de negócio tem pelo menos um teste nomeado com o ID, por exemplo `test_RN42_senha_wifi_minimo_8_caracteres`.

## 5. Definition of Ready (história)
- RF/RN identificados; critérios de aceite em Gherkin; dependência de integração mapeada; layout (se houver tela) aprovado.

## 6. Definition of Done
- Código revisado e mesclado; testes do nível adequado passando; documentação atualizada (RN, OpenAPI, ADR se houver decisão); sem segredo em código; acessibilidade básica verificada; funcionando em staging; item da matriz de rastreabilidade atualizado.

## 7. Ambientes
| Ambiente | Uso | Dados |
|---|---|---|
| dev | Local com docker-compose | Mocks |
| staging | Homologação | SGP de homologação / sandbox do gateway |
| production | Assinantes | Reais |

## 8. Fases (proposta)
| Fase | Entrega |
|---|---|
| Sprint 0 | Spikes de integração (04 §8), contas nas lojas, setup do monorepo/CI, protótipo de telas |
| Fase 1 | Login, contratos, faturas, Pix, documentos, status, push financeiro |
| Fase 2 | Chat AbbyChat, speedtest (celular + CPE), Wi-Fi |
| Fase 3 | Cartão + recorrência, assinatura eletrônica, avisos de massiva |
| Beta | TestFlight / teste fechado com ~50 assinantes da Vips |
| Lançamento | Publicação nas lojas |
