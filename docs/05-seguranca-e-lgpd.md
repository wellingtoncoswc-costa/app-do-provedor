# 05 — Segurança e LGPD

## 1. Autenticação e sessão
- CPF/CNPJ + OTP (RN-01). **CPF não é segredo**: aparece em boletos, notas e vazamentos públicos. Login sem segundo fator permitiria a qualquer pessoa ver faturas, contratos e **trocar a senha do Wi-Fi de terceiros**.
- Access token JWT de 15 minutos; refresh token opaco e rotativo, vinculado ao aparelho, com detecção de reuso (reuso → revoga todos os tokens).
- Biometria é uma **trava ligada às biometrias do aparelho** (RN-04): um valor aleatório no SecureStore com `requireAuthentication` que o sistema invalida quando digitais ou rosto mudam; nesse caso a sessão guardada é apagada e o assinante volta ao código por WhatsApp ou e-mail. O refresh token fica no Keychain/Keystore comum (não no item protegido), porque é renovado a cada ~15 min e cada escrita num item protegido exigiria a biometria. Só é provável num aparelho real (emulador e simulador não pedem biometria).
- Rate limit: OTP 3 envios / 15 min por documento e 10 / hora por IP.

## 2. Modelo de ameaças (STRIDE resumido)

| Ameaça | Exemplo | Controle |
|---|---|---|
| Spoofing | Login com CPF de outra pessoa | OTP no contato cadastrado (RN-01) |
| Tampering | Alterar `contractId` na requisição | Autorização por recurso: o contrato precisa pertencer ao documento do token |
| Repudiation | "Não fui eu que troquei o Wi-Fi" / "não assinei" | Auditoria (RN-47) e evidências (RN-23) |
| Information disclosure | Enumerar clientes pelo CPF | Resposta neutra: CPF sem cadastro recebe contatos falsos e estáveis, sem envio (RN-02, ADR-0008); limite por IP; senha do Wi-Fi nunca em logs |
| DoS | Disparo de OTP em massa (custo de envio) | Limite por documento (3 envios/15 min), teto global de envios por tenant (500/h) e limite por IP só anti-inundação (alto, por causa do CGNAT); captcha invisível fica para depois, se houver abuso |
| Elevation | Acesso a dados de outro tenant | `tenant_id` no token + RLS (RF-071) |
| Elevation | Injeção de prompt faz o agente de IA alterar a CPE de outro contrato ou fora da *allowlist* | O contrato vem da sessão, não do texto; o BFF valida tudo; `wifi.apply` exige a confirmação do assinante (RN-49) |
| Elevation | Supervisor executa ação de Admin | Permissão do AbbyChat revalidada no BFF por endpoint (RN-81) |

## 3. Pagamentos
- Cartão e recorrência via **API do SGP**. O objetivo é o escopo PCI reduzido (SAQ A): tokenização no SDK/página do gateway, e a Abby não guarda PAN nem CVV.
- **Atenção**: se a API do SGP exigir que o BFF envie o número do cartão, todo o BFF e o servidor (que é o mesmo do AbbyChat) entram no escopo PCI DSS completo. Nesse caso, a recomendação é **não** fazer o cartão pelo app até existir tokenização, e manter Pix/boleto (R-09).
- Webhooks do gateway validados por assinatura HMAC e idempotência (`event_id`).

## 4. LGPD

| Item | Definição |
|---|---|
| Controlador | Vips Fibra (cada tenant é controlador dos dados dos seus assinantes) |
| Operador | Abby Systems |
| Instrumento | **Contrato de tratamento de dados (DPA)** entre a Abby e cada tenant — necessário antes do lançamento |
| Bases legais | Execução de contrato (faturas, documentos, Wi-Fi, suporte); obrigação legal (fiscal); legítimo interesse (segurança e antifraude); consentimento (geolocalização na assinatura, notificações não essenciais) |
| Dados tratados | Nome, CPF/CNPJ, contato, endereço do contrato, dados financeiros das faturas, token do cartão, IP, ID do aparelho, testes de velocidade, dispositivos conectados (MAC/nome), mensagens e mídias do chat |
| Retenção | Testes: 12 meses; auditoria Wi-Fi: 5 anos; evidências de assinatura: durante o contrato + 5 anos; logs técnicos: 90 dias; dados fiscais: no SGP, conforme a lei |
| Direitos do titular | Acesso, correção (via provedor), exclusão dos dados do app (RF-009), portabilidade sob pedido |
| Documentos a produzir | Política de privacidade (por tenant, com a Abby como operadora): **rascunho da Vips Fibra em [`legal/politica-de-privacidade-vips-fibra.md`](legal/politica-de-privacidade-vips-fibra.md)**, com campos a preencher. Termos de uso do app e RIPD (relatório de impacto) — **a desenvolver (resposta 39)** |

## 5. Exigências das lojas
- **Apple**: política de privacidade com URL pública; "Nutrition labels" de privacidade; conta de demonstração para o revisor (com OTP fixo para um CPF de teste); diretriz 4.2.6 (ver ADR-0004).
- **Google Play**: formulário de Segurança dos dados; política de privacidade; conta de organização com D-U-N-S; declaração de permissões (localização, se usada).
- Permissões pedidas só no momento de uso: notificações, câmera/galeria (anexos), microfone (áudio no chat), localização (opcional na assinatura; **o Android exige localização para ler o SSID da rede Wi-Fi atual no speedtest**).

## 6. Verificação
- OWASP MASVS L1 (app) e ASVS L2 (BFF), checklist no PR de release.
- SAST (Semgrep), análise de dependências (Dependabot/Renovate), secret scanning no CI.
- Pentest externo ou interno antes do lançamento público.
