# Abby Assinante — app mobile

App Android/iOS (React Native + Expo SDK 58, TypeScript strict, Expo Router). White-label: um build por provedor.
Primeiro tenant: **Vip's Fibra Cliente**.

## Rodar

```bash
npm install
TENANT=vips-fibra npx expo start      # BFF local em http://localhost:8000 (services/bff)
```

Biometria e SecureStore exigem um *development build* (`npx eas-cli@latest build --profile development`), não o Expo Go.

## Builds (EAS)

Os perfis estão em `eas.json`. O tenant é escolhido por `TENANT` (padrão `vips-fibra`) e a URL do BFF vem de `tenants/<id>/tenant.json`.

| Perfil | Para quê | BFF |
|---|---|---|
| `development` | Development client (hot reload) | `localhost:8000`, ou o que `API_URL` indicar |
| `preview` | APK/IPA de teste, instalado direto no celular | **BFF de produção** (`https://api-app.vipsfibra.com.br`) |
| `vips-fibra-production` | Build das lojas | **BFF de produção**; `API_URL` é ignorada |

**Primeira vez** (feito por quem é dono da conta Expo da Vip's Fibra):

```bash
npx eas-cli@latest login
cd apps/mobile && npx eas-cli@latest init     # cria o projeto no EAS e mostra o projectId
# copie o projectId para tenants/vips-fibra/tenant.json, no campo "easProjectId" (o eas init não grava em app.config.ts dinâmico)
```

**Android de teste** (APK instalável direto, não exige conta Google):

```bash
npx eas-cli@latest build --platform android --profile preview
```

O EAS devolve um link/QR para baixar o APK. No celular, permita instalar de fonte desconhecida.

**iOS de teste** exige conta **Apple Developer paga** (distribuição interna ad hoc, com o UDID de cada aparelho) e os certificados que o EAS gera para você.

### Cuidados

- Não há ambiente de homologação: o build `preview` e o de produção falam com o **BFF de produção e o SGP de produção**. Teste com **o seu próprio CPF e contrato**, nunca com o de um cliente. Gerar Pix cria uma cobrança real.
- Em desenvolvimento, `localhost` não funciona num celular real. Aponte para o IP do computador (ou um túnel) **sem rebuild**: `API_URL=http://192.168.0.10:8000 npx expo start` (o development client lê a configuração do servidor do Expo).
- `API_URL` só vale fora de produção, de propósito: um build de loja não pode ter a URL trocada por variável de ambiente (há teste para isso em `src/tenant.test.ts`).
- O login por **e-mail** já funciona em produção; por **celular/WhatsApp** só depois que o AbbyChat for implantado com a rota de OTP (ver `docs/pendencias.md`).

### Contas das lojas (responsabilidade do Wellington)

Apple Developer Program (exige **D-U-N-S** da empresa) e Google Play Console, em nome da Vip's Fibra. Sem elas não há publicação nas lojas nem build iOS de teste. Também são necessários antes da publicação: política de privacidade pública e os textos/capturas das lojas.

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
| 13 Atendimento (chat) | Texto, **foto, PDF e mensagem de voz** (T6a + T6b): histórico, tempo real por WebSocket, envio otimista com reenvio. Push (T6c) pendente; o cartão de senha do Wi-Fi e os atalhos são da T7. Desligado até o BFF habilitar o chat (piloto por CPF). **Usa módulos nativos novos: exige um build do EAS novo.** |
| 14 Documentos | **Notas fiscais em PDF** (últimas 2, "Ver todas") e **contrato, termo de adesão (texto) e termo de comodato** (T10). Sem XML (a Vip's emite nota modelo 21), sem o cartão de assinatura e sem contrato de fidelidade: a assinatura eletrônica está adiada e o SGP não tem esses modelos cadastrados. Os PDFs vêm pelo BFF para o cache do app (o RF-009 apaga). Atalho no Início. **Precisa do BFF com o PR #18 implantado.** |
| 15 Minha conta | Parcial (trocar contrato, sair) |
| 07–14 | Fases 2 e 3 (cartão, documentos, speedtest, Wi-Fi, chat, notificações) |
