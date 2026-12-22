# Pendências em aberto

Itens que dependem de decisão ou ação do Wellington e que não bloqueiam o desenvolvimento. Atualizar a cada PR; remover o que for resolvido.

## T1 — Spike do SGP (parte B)
Ações com efeito no SGP de **produção** (não há homologação). Fazer com fatura/contrato/cartão de teste definidos por ele, caso a caso.

| # | Item | O que falta |
|---|---|---|
| 1 | Formato de `Fatura – Gerar PIX` | Uma fatura aberta de teste (já existe) e a confirmação para gerar o Pix. Ajustar `SgpClient.gerar_pix` e os testes. |
| 3 | `Cartão de Crédito - Cadastrar` só com `payment_token` | Gateway Efí e um cartão de teste; token gerado no aparelho. |
| 4 | Tempo da baixa do Pix em `Fatura – Listar` | Pagar um Pix real de valor baixo e cronometrar. Define o intervalo do polling. |
| 7 | Limite de requisições (*rate limit*) do SGP | Teste de carga controlado em horário de baixa; risco para o SGP que atende os assinantes. |
| — | Status não observados | `contratoStatus` suspenso, reduzido e cancelado; `statusid` de fatura cancelada. Só foram vistos "Ativo", "Gerado" (1) e "Pago" (2). |

## T2 — OTP por WhatsApp e e-mail (PRs app-do-provedor#5 e telecomia#105)
1. Criar e submeter o template de **Autenticação** no 360dialog/Meta (texto em `docs/APP_OTP_TEMPLATE.md` do PR do AbbyChat).
2. Mesclar e **implantar** telecomia#105 e definir `APP_OTP_API_KEY` no backend do AbbyChat.
3. Conta SMTP para o remetente, com **SPF e DKIM** do domínio (senão o e-mail cai em spam).
4. Preencher `BFF_ABBYCHAT_OTP_URL/KEY` e `BFF_SMTP_*` no `.env` do BFF (valores só no `.env`, nunca no repositório).
5. Teste ponta a ponta: número e e-mail de teste e um "pode enviar".
6. SMTP: só STARTTLS (porta 587). SSL direto (465) não é suportado; se o provedor exigir, ampliar o `SmtpOtpSender`.
7. A rota interna do AbbyChat não deve ficar exposta publicamente sem restrição de IP.

## T3 — aparelhos e login (PR #8)
1. **Testar a tela de aparelhos num celular.** O app só foi validado por `typecheck`, `lint`, `jest` e bundle do Android; ninguém viu a tela rodando. Conferir o fluxo (listar, remover outro, sair do atual) e o visual contra a tela 15 do design.
2. **Ajustar os limites com dados reais.** A Vip's usa CGNAT, então os limites por IP são altos (300 `iniciar`, 60 `enviar-codigo` por 15 min) e o que protege é o **teto global de 500 envios de OTP por hora** por tenant. São palpites: confirmar o volume real de logins. Se o teto for atingido, **ninguém** pede código até a janela virar. Variáveis: `BFF_LIMITE_IP_INICIAR`, `BFF_LIMITE_IP_ENVIAR`, `BFF_LIMITE_GLOBAL_ENVIOS_HORA`.
3. **`BFF_IP_HEADER` no Nginx (T4):** o Nginx deve sobrescrever `X-Real-IP` com o IP real e o BFF usar `BFF_IP_HEADER=X-Real-IP`. Sem isso o limite vale por IP do proxy.
4. Captcha invisível: só se houver abuso depois da resposta neutra e dos limites.
5. A tela de aparelhos reaproveita o padrão visual da tela 12 (a tela 15 só tem a linha de entrada); se o design quiser outra aparência, ajustar.

## T4 — infra de produção do BFF (PR #9) — **no ar em 2026-12-09**
Feito: Nginx + TLS (Let's Encrypt, vence em 09/03/2027), BFF e Redis no projeto `abby-assinante-prod`, OTP por e-mail (SMTP Titan, autenticação validada e e-mail de teste enviado), backup diário do Redis no cron (03:17, retenção de 7 dias). O resto do servidor não foi alterado (conferido por `docker ps`, portas e redes antes/depois).
Falta:
1. **Confirmar que o e-mail de teste chegou** e em qual pasta (caixa de entrada ou spam). Se cair em spam, conferir **SPF e DKIM** de `vipsfibra.com.br` no Titan.
2. **WhatsApp: NO AR (2026-12-09).** AbbyChat implantado do `main` (#105, #106 e #107), rede `abby-app-otp` e BFF ligados. O modelo `otp_app_vips_fibra` (Autenticação, pt_BR, botão "Copiar código") existe na conta do canal 2 (**Vips Fibra Itabela**, número final 7576), e `APP_OTP_CHANNEL_ID=2` faz o código sair desse número. Verificado de ponta a ponta: BFF → rota interna do AbbyChat → Meta, com mensagem recebida no celular do Wellington. Com isso, **celular/WhatsApp e e-mail** entram no app.
   - **Atenção:** a rota usa o canal fixado em `APP_OTP_CHANNEL_ID`. Se esse canal for desativado, o OTP responde 503 (de propósito: não cai em outro número). Se o Wellington preferir outro número, criar o modelo na conta dele e trocar o id.
   - O login real (CPF de cliente → OTP) **não foi testado de ponta a ponta**, porque enviaria o código ao contato de um cliente real. O envio foi validado com o número do Wellington.
   - **Incidente da implantação (2026-12-09, ~12:33 a 12:36):** o `.env` do AbbyChat sumiu durante a troca de branch/`compose up`. O compose rodou sem ele, usou a senha **padrão** do Postgres e recriou o contêiner do Postgres (dados preservados no volume); o backend subiu sem conseguir autenticar no banco (`password authentication failed`) por cerca de 2 minutos. Corrigido restaurando o `.env` do backup feito minutos antes (`.env.bak-2026-12-09_1233`) e recriando **só o backend** (`--no-deps`). Depois: 0 erros de autenticação e `SELECT 1` ok. **A causa do sumiço do `.env` não foi identificada** (não foi o git: o arquivo não está versionado em nenhum commit, o `.gitignore` é idêntico e não há hooks).
   - **Efeito colateral a lembrar:** nesse intervalo o backend rodou com `JWT_SECRET_KEY` vazio; tokens emitidos nele não valem mais (quem logou nesses 2 min precisa entrar de novo).
   - **Antes do próximo deploy no AbbyChat:** (a) guardar uma cópia do `.env` **fora** da pasta do projeto e conferir que ele existe antes do `compose up`; (b) o contêiner do Postgres foi recriado com a senha padrão no ambiente (inofensivo, pois a senha vale só na primeira criação do volume), mas o próximo `docker compose up -d` completo vai recriá-lo de novo com a senha certa (alguns segundos de indisponibilidade); (c) o `.env.bak-2026-12-09_1233` ainda está na pasta do AbbyChat com todos os segredos (modo 600): mover para fora ou apagar quando não for mais necessário.
3. `HEAD /saude` e `HEAD /pronto` devolvem 405: um monitor de disponibilidade por `HEAD` acharia o BFF fora do ar. Aceitar `HEAD` ou monitorar por `GET`.
4. A URL do BFF em `apps/mobile/tenants/vips-fibra/tenant.json` precisa apontar para `https://api-app.vipsfibra.com.br` (T5).
5. **Decisões:** usar Sentry (precisa de conta e DSN; desligado sem `BFF_SENTRY_DSN`); retenção dos logs do Nginx, que guardam o IP (LGPD).
6. O backup fica na mesma máquina que o Redis: copiar para fora do servidor se a sobrevivência a uma falha do disco importar. O arquivo contém CPF/CNPJ (chaves do Redis): trate como dado pessoal.

## T5 — builds do app (PR #10)
Feito: URL do BFF de produção no tenant, `API_URL` seguro (ignorado em produção), `easProjectId` opcional e guia no `apps/mobile/README.md`. **Nenhum build foi feito** (exige login na conta Expo).
Falta (Wellington):
1. `npx eas-cli login` e `eas init` (conta Expo da Vip's Fibra); copiar o `projectId` para `tenants/vips-fibra/tenant.json` (`easProjectId`).
2. `eas build --platform android --profile preview` e instalar o APK num celular. **Testar com o seu próprio CPF e contrato**: não há homologação, o app fala com o BFF e o SGP de produção.
3. Confirmar no APK que a URL é a de produção (só um build real prova; as constantes do `app.config` são embutidas pelo build nativo).
4. `contatoWhatsApp` em `tenant.json` ainda é um placeholder (`[WHATSAPP-DA-VIPS]`); hoje nenhuma tela o usa, mas o chat (T6) vai precisar.
5. **Apple Developer (exige D-U-N-S)** e **Google Play Console** em nome da Vip's Fibra, política de privacidade pública e materiais das lojas. Sem a conta Apple não há build iOS de teste.

## T6a — chat de texto do app (telecomia#108, app-do-provedor#13 e a Parte C)
Pronto no código, **nada implantado**. Falta, nesta ordem:
1. Mesclar telecomia#108 e o PR do BFF (#13) e o da tela do app; implantar o AbbyChat com a trava do `.env` (cópia fora da pasta e conferir que existe).
2. Gerar as chaves (`APP_CHAT_API_KEY` = `BFF_CHAT_ABBYCHAT_KEY`; `APP_CHAT_BFF_KEY` = `BFF_CHAT_CALLBACK_KEY`) e colar direto nos arquivos; reinstalar o Nginx (`/internal/` bloqueado e WebSocket).
3. BFF com `BFF_CHAT_HABILITADO=true` e `BFF_CHAT_DOCUMENTOS_PILOTO=<CPF do Wellington>`. Roteiro em `docs/deploy-producao.md`.
4. **Teste de ponta a ponta com o app real** (build do EAS): a conversa aparece na fila real dos atendentes, a IA responde (consome crédito) e um atendente responde pelo AbbyChat. Nada disso foi exercitado: a tela nunca foi vista rodando num celular.
5. Só depois esvaziar a lista de piloto.
   - **Piloto aberto em 2026-12-13 (antes do passo 4):** no build de 12/12 o chat deu 403 (`ChatForaDoPiloto`) porque o CPF usado no login não era o da lista. A lista (`BFF_CHAT_DOCUMENTOS_PILOTO`) foi **esvaziada** em produção e o BFF recriado (mesma imagem `25639f8`); o chat vale para qualquer assinante. Cópia do `prod.env` anterior em `~/backups-env/`. Para voltar a restringir, preencha a variável com o CPF e recrie só o BFF. Teste do passo 4 (2026-12-13): mensagem enviada pelo app chegou e **apareceu na fila do AbbyChat**. A resposta da IA e a de um atendente também chegaram no app: **passo 4 concluído**.
Limitações conhecidas: sem limite de conexões WebSocket por documento; um assinante com vários contratos tem uma conversa só; anexos aparecem como aviso (T6b); sem push (T6c); os atalhos e o cartão de senha do Wi-Fi do design 13 são da T7.

## T6b — mídia no chat (telecomia#110, #16 e #17, todos mesclados)
**Implantado (conferido em 2026-12-14):** BFF `25639f8` e AbbyChat (`/var/www/telecomia`, com o #110) no ar; `conf.d/api-app.conf` do Nginx igual ao do repositório (upload de 11 MB, sem o 413). Falta, nesta ordem:
1. ~~Implantar AbbyChat, BFF e Nginx~~: feito.
2. **Instalar o APK novo do EAS** (build de 2026-12-14): o app ganhou módulos nativos (`expo-image-picker`, `expo-document-picker`, `expo-audio`, `expo-file-system`, `expo-sharing`) e permissões. O APK anterior não os tem.
3. **Teste num celular real, nos dois sistemas** (nada disto foi visto rodando): galeria e câmera (iOS devolve JPEG com o modo `Compatible`? Android pede a câmera?), PDF, gravação de áudio e o envio automático aos 3 min, miniatura de foto, abrir PDF (`File.preview` com *fallback* para o compartilhar), tocar áudio, reenvio após falha, anexo que o atendente devolve.
4. Conferir no painel do AbbyChat que o atendente **vê** a foto/PDF/áudio do assinante e que a transcrição do áudio funciona (chave do Whisper).
5. ~~RF-009 e o cache de anexos~~: resolvido neste PR. `limparDadosLocais` agora chama `limparCacheAnexos()` (com teste); a exclusão de dados apaga também as fotos e PDFs baixados.
Limitações: sem antivírus nem reencode de imagem; vídeo, Pix/QR e anexo por URL externa (ex.: boleto no SGP) aparecem só como aviso; áudio limitado a 3 min pelo app e 5 MB pelo servidor; o BFF lê o arquivo na memória (até 10 MB) para validar os bytes.

## RF-009 — excluir dados do app (#15, mesclado)
No `main`; falta implantar. Falta:
1. **Política de privacidade e termos** (URL pública, exigida pelas lojas). Rascunho da política em `docs/legal/politica-de-privacidade-vips-fibra.md`: falta preencher os campos entre colchetes, publicar no site e informar a URL nas lojas. Ela precisa descrever: o que a exclusão apaga, que o **chat é mantido como registro de atendimento** e **como pedir a exclusão das conversas** (hoje é manual, pela Vip's Fibra; definir o canal e o prazo).
2. **Google Play** pede também uma **URL web** para solicitar a exclusão da conta/dados (formulário de Segurança dos dados) e **Apple** exige a exclusão iniciada no app (feita). Definir a página.
3. Quando entrarem **push (T6c), preferências e histórico de testes (T8)**, incluí-los em `AuthService.excluir_dados` (RN-31).
4. Refresh tokens criados antes deste PR não têm o índice e só expiram sozinhos (até 90 dias). Em produção não havia assinantes reais.
5. A tela nunca foi vista num celular. A confirmação é só um diálogo (sem novo OTP).

## T10 — documentos (PR do BFF; o app vem depois)
Levantamento no SGP real em 2026-12-10 (ADR-0013, `docs/08`). Decisões do Wellington: assinatura adiada, só PDF, termos convertidos em texto, sem cancelamento.
1. **Assinatura eletrônica (RF-022/023): v1 pela Central do SGP** (2026-12-15). `Assinaturas` exige login e senha da central do cliente, então a tela Documentos tem o cartão "Assinatura digital" que abre `centralweb/assinaturas` no navegador (`central.assinaturasUrl` no `tenant.json`; o cartão de cadastro de cartão usa `central.cartaoUrl`). A Central web entra só com CPF/CNPJ; a API `centralapp` pede token de aplicativo da central e senha conforme o modo de autenticação (confirmar com a TSMX/Abby se o modo só-CPF permite listar assinaturas e mostrar o status no app). Sem status no app: não há destaque de termo pendente na home (RN-22). Perguntar à TSMX/Abby se há variante com token+app para integrar de verdade. Precisa de build novo; não visto num aparelho.
2. **XML (RF-020):** a Vip's emite nota modelo 21 (sem XML). Só muda se passar a emitir NFCom.
3. **`status` da nota:** só se viu o `2`. Confirmar o significado de cada código (hoje só se esconde a nota com `data_cancela` preenchida; o SGP manda o texto `"None"` quando não cancelada).
4. **Período de 12 meses (RN-20):** confirmar.
5. **O BFF novo precisa ser implantado** (`up -d --build --no-deps bff` com o override de rede, guardando a imagem `:anterior`); sem Nginx nem AbbyChat.
6. Um assinante cujo modelo de comodato/adesão não esteja cadastrado vê "documento indisponível" (404 `DOCUMENTO_INDISPONIVEL`): a tela do app precisa tratar.

## T12 — gestão de assinantes no painel (recorte 1; PR do BFF, depois AbbyChat)
Plano em `docs/superpowers/plans/2026-12-10-t12-gestao-de-assinantes.md` (local). Cobre RF-080, RF-083 (aparelhos), RF-084 e RF-087.
1. **No ar em 2026-12-11.** BFF (`761a0e3`) e AbbyChat (backend e painel) implantados; chaves `BFF_ADMIN_KEY`/`APP_ADMIN_KEY` iguais. Verificado: sem chave ou chave errada → 401; `/internal/admin/*` pela internet → 404. **Falta:** consultar o próprio CPF no painel (App do Assinante) e conferir que a auditoria grava; a tela nunca foi vista rodando.
2. **Fora do recorte:** avisos e notificações (RF-081/082, dependem do push T11), auditoria de Wi-Fi (T7), histórico de velocidade (T8), termos (assinatura adiada), métricas (RF-085, quase sem dado) e flags/textos (RF-086, a config do tenant é arquivo).
3. **Confiança:** o BFF confia no AbbyChat para a identidade do usuário (revalida o perfil de cada ação, mas um AbbyChat comprometido poderia forjá-lo).

## T11 — push e central de notificações (BFF e app)
Pronto no código, **nada implantado**. Entregue: registro do token Expo por aparelho, central de notificações no Redis (50 itens, 90 dias), preferências (só `avisos_gerais` e `marketing` podem ser desativadas, RN-63), push de nova resposta do chat (RF-054, no máximo 1 a cada 5 min e só com o chat fechado), job diário de lembretes (RF-060/061: fatura gerada, D-3, D0), exclusão de dados apaga tudo (RN-31), aparelho revogado deixa de receber.
Falta:
1. **Android (FCM):** projeto Firebase `vips-fibra-cliente` criado e `google-services.json` no repositório (`apps/mobile/tenants/vips-fibra/`, apontado pelo `app.config.ts`; liberado no `.gitleaks.toml` por decisão do Wellington). **Falta enviar a chave de conta de serviço ao EAS** (`npx eas-cli credentials` → Android → production → Google Service Account → FCM V1; o arquivo `.json` nunca vai para o Git) e, opcionalmente, restringir a chave de API do Firebase ao pacote `br.com.vipsfibra.cliente` no Google Cloud Console. iOS: chave APNs, que depende da conta Apple (T5).
2. **No ar desde 2026-12-12:** o BFF com push, central e lembretes (e, no mesmo dia, o histórico de velocidade do T8) e o **cron das 9h e das 15h** no usuário `vipsfibra` (`0 9,15 * * *`, log em `/home/vipsfibra/logs/lembretes.log`, fuso America/Sao_Paulo). O job tem rodado com `documentos=0` porque nenhum aparelho registrou push ainda. Se o contêiner `abby-assinante-prod-bff-1` for recriado com outro nome, o cron falha sem avisar: ajustar a linha do `crontab -e`.
3. **Novo build do EAS** (módulo nativo `expo-notifications`) e teste num celular: permissão, token chegando ao BFF, push do chat com o app fechado, toque abrindo a tela certa, central e preferências. Nada disso foi visto rodando.
4. Limitações: na **primeira** varredura de cada documento só se grava a base (quem ganhar fatura entre o registro do token e essa varredura não recebe "nova fatura"); "sem recorrência ativa" (RN-61) adiada até existir cartão recorrente; fatura "gerada" é a primeira vez que o job a vê (o SGP não informa a data de emissão); sem limite de requisições nas rotas de push (exigem sessão e o `PUT` é idempotente).
5. **Resolvido no code review:** o push financeiro recusado pelo Expo entra numa fila e é reenviado pelas varreduras seguintes (por até 12 h; por isso o cron roda às 9h **e às 15h**); a central usa lista e conjunto atômicos do Redis (sem perder gravação simultânea); as marcas de "já avisado" são apagadas na exclusão de dados; as chaves por documento usam o hash do CPF. **Ainda guardam o CPF:** só o índice `docs` e a fila `pendentes` (o job precisa dele para consultar o SGP). **Limite:** um push de chat recusado pelo Expo não é reenviado (uma notificação de horas atrás não ajuda).
6. Fora do recorte: RF-062 (pagamento confirmado, exige polling frequente do SGP) e RF-063 (manutenção, vem com os avisos do painel).

## T11 (app) — push e central de notificações
No código, **nada visto rodando**. FCM V1 enviado ao EAS e build `preview` disparado em 2026-12-14 (`755c3b94`). Falta: instalar o APK e testar num celular (permissão, token, toque abrindo `/faturas` e `/suporte`, central, preferências, contador no sino). Sair e a exclusão de dados tiram o token do servidor; sem permissão de notificação o app funciona e a central continua listando. O ícone e a cor do push do Android usam os padrões do plugin (sem ícone próprio da marca ainda).

Resolvido no code review do app: o diálogo do sistema só aparece depois de uma explicação ("Agora não" é lembrado e as preferências têm o botão "Ativar notificações"); preferências otimistas; todo `sair()` da sessão tira o token de push (até 3 s de espera; sem rede o token fica no servidor até a família expirar, e o BFF já ignora famílias revogadas); toque no push marca a notificação como lida e não se repete após novo login; sem banner de push por cima da própria central. **Ainda aberto:** nada disso foi visto rodando num celular.

## T8 (celular) — teste de velocidade e biometria
Pronto no código, **nada implantado e nunca visto rodando**.
1. **Certificado do servidor de teste: resolvido em 2026-12-15.** A renovação falhava porque o `renewal.conf` usava `authenticator = standalone` (porta 80 ocupada pelo Apache). Trocado para `apache` (certbot 0.28.0, `certbot renew` pelo cron/anacron do sistema); novo certificado vence em 2027-03-15 e `infra/verificar-speedtest.sh` termina em PRONTO. Backup em `/root/letsencrypt-bak-20261215.tgz` no servidor. O OoklaServer da 8080 não foi verificado (o app usa só a 443 em `/speedtest`). Falta: conferir a renovação automática por volta de 2027-02-13 e testar no aparelho.
2. **Implantar o BFF** (rotas `/v1/contratos/{id}/velocidade`; histórico no Redis, 200 itens e 12 meses por contrato, no máximo 10 testes por contrato por hora).
3. **No aparelho:** 4 conexões × 10 s dão um número plausível (comparar com um medidor conhecido); dados móveis aparecem com o aviso e **não** entram no histórico; contrato suspenso bloqueia; biometria: ativar, cadastrar uma digital nova e ver a sessão cair com a mensagem. O upload mede o progresso do envio e pode superestimar levemente; os números vêm do app (diagnóstico, não prova).
4. **Fora do recorte:** RF-032 (teste na CPE, depende do ACS, T7), faixa Wi-Fi 2,4/5 GHz (feita depois na aba Wi-Fi: sinal e banda só no Android, em `feat/analise-wifi`), visão do atendente no AbbyChat (aba no painel, no molde do T12) e a ferramenta `speedtest.history` do agente de IA.
5. `expo-local-authentication` deixou de ser usado no código (a biometria passou a usar o SecureStore); a dependência e o plugin continuam no `package.json` e no `app.config.ts`. **Se for removê-los, mantenha o `NSFaceIDUsageDescription` do `infoPlist`**: o `requireAuthentication` do SecureStore precisa dele no iOS.
6. **Migração da biometria:** quem ativou a biometria na versão anterior (só o sinalizador, sem o valor protegido) cairia como "biometrias alteradas" no primeiro uso. Como nenhum build de loja foi distribuído, não há migração; testadores de builds antigos precisam entrar de novo uma vez.
7. **Limites conhecidos do teste:** o upload mede o progresso do envio e usa blocos de 4 MB (o `upload.php` do servidor antigo pode ter limite de 8 MB por POST); o app não corrige o custo de ~1 GB de dados em planos rápidos além do aviso e da confirmação em dados móveis.

## Contas das lojas (T5)
Apple (D-U-N-S) e Google da Vip's Fibra: tarefa do Wellington.

## Fluxo de PRs (estado em 2026-12-09)
- **app-do-provedor:** #3 mesclado. Abertos e **empilhados**, a mesclar nesta ordem: **#4** (base `main`) → **#5** → **#8** → **#9**, trocando a base de cada um para `main` ao mesclar o anterior. **#6** (este documento) e **#10** (T5) são independentes, com base `main`.
- **telecomia (AbbyChat):** #105 e #106 mesclados **e implantados** (ver T4, item 2).
- ⚠️ **A pasta de deploy do BFF (`/home/vipsfibra/app-do-provedor`) precisa ficar numa branch que tenha `infra/`** (hoje `feat/t4-infra-producao`): o cron do backup chama `infra/backup-redis.sh`, que só existe nessa branch até o #9 ser mesclado. Trocar de branch aqui antes disso faz o backup das 03:17 falhar. Depois do #9 mesclado, voltar para `main`. Trabalho novo deve usar `git worktree` (ex.: `/home/vipsfibra/worktrees/`).

## Decisões em aberto
- Versionar ou não a coleção do SGP (`docs/API-SGP/`) num repositório público. Hoje está só local e não rastreada.
- E-mail como canal de OTP e e-mail como contato: quem só tem contato que não seja celular, WhatsApp ou e-mail não consegue entrar (ADR-0007).
