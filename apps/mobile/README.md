# Abby Assinante — app mobile

App Android/iOS (React Native + Expo SDK 58, TypeScript strict, Expo Router). White-label: um build por provedor.
Primeiro tenant: **Vip's Fibra Cliente**.

## Rodar

```bash
npm install
TENANT=vips-fibra npx expo start      # BFF local em http://localhost:8000 (services/bff)
```

Biometria e SecureStore exigem um *development build* (`npx eas-cli@latest build --profile development`), não o Expo Go.

## Qualidade

```bash
npm run typecheck
npm run lint
npm test
```

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `src/app/` | Rotas (Expo Router). `(auth)`: login, código, contratos. `(app)`: abas. `pix/[faturaId]` |
| `src/api/` | Cliente do BFF (renovação automática do token), tipos e hooks (TanStack Query) |
| `src/session/` | Sessão (Zustand). Refresh token e ID do aparelho no SecureStore |
| `src/components/` | Botão, campo, cartão, selo, ícones |
| `src/theme/` | Tema gerado de `design/tokens.json` (`npm run sync-tokens`) |
| `tenants/<id>/` | Nome, bundle id, URL da API, ícones e logos de cada provedor |

## Situação (Sprint 0)

| Tela do design | Situação |
|---|---|
| 01 Login · 02 Código · 03 Contratos | Implementado (ligado ao BFF) |
| 04 Início · 05 Faturas · 06 Pix | Implementado (ligado ao BFF) |
| 16 Início suspenso | Implementado como variação do Início |
| 15 Minha conta | Parcial (trocar contrato, sair) |
| 07–14 | Fases 2 e 3 (cartão, documentos, speedtest, Wi-Fi, chat, notificações) |
