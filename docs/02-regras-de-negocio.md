# 02 — Regras de Negócio

Cada regra tem identificador fixo. Regras marcadas **[PENDENTE]** dependem de uma decisão em [99](99-decisoes-pendentes.md).

## Acesso (RN-01 a RN-09)

| ID | Regra |
|---|---|
| RN-01 | O login exige **CPF/CNPJ + código OTP** enviado a um telefone ou e-mail cadastrado no SGP. CPF/CNPJ sozinho não autentica. O OTP tem 6 dígitos, vale 5 minutos e permite 5 tentativas; depois disso, bloqueio de 15 minutos. *(Decidido em 2026-12-09.)* |
| RN-02 | CPF e CNPJ são validados pelo dígito verificador antes da consulta ao SGP. Para não revelar quem é cliente, a resposta é a mesma quando o documento não existe ("Se houver cadastro, enviaremos o código"). |
| RN-03 | Situação do contrato × acesso: **ativo** → acesso total; **suspenso** → acesso com aviso e **teste de velocidade bloqueado** (no celular e na CPE); as demais funções continuam liberadas, incluindo o Wi-Fi; **cancelado** → sem acesso. Um documento com pelo menos um contrato ativo ou suspenso pode entrar e vê apenas esses contratos. |
| RN-04 | A biometria só destrava o token guardado no aparelho e não substitui o OTP. A sessão expira após 90 dias sem uso, ou quando os dados de biometria do aparelho mudam. |
| RN-05 | Na troca de contrato, todo o contexto (faturas, documentos, Wi-Fi, chat) muda junto. O último contrato usado fica salvo como padrão. |
| RN-06 | No máximo 5 aparelhos ativos por documento; o 6º login revoga o mais antigo. Entrar de novo pelo **mesmo aparelho** reaproveita a vaga (não conta como outro). O assinante pode listar e revogar os aparelhos (RF-008), e a revogação vale na hora. |

## Financeiro (RN-10 a RN-19)

| ID | Regra |
|---|---|
| RN-09 | Credenciais `token`+`app` do SGP dão acesso à base inteira: ficam só no BFF, e o BFF autoriza cada requisição verificando se o contrato pertence ao documento autenticado. Campos sensíveis devolvidos pelo SGP (ex.: `contratoCentralSenha`) são descartados no adaptador e nunca vão para log. |
| RN-10 | A fonte da verdade de faturas e baixas é o SGP. O app não calcula juros nem multa: exibe o valor atualizado que o SGP devolve. |
| RN-11 | O histórico de pagamentos mostra os últimos **6 meses** a partir da data atual. |
| RN-12 | O Pix exibido é o da cobrança gerada pelo SGP/gateway para aquela fatura. Para fatura vencida, vale o Pix com valor atualizado, se o SGP o regenerar. **[validar no spike]** |
| RN-13 | Uma fatura só aparece como "paga" após a confirmação do gateway/SGP. Enquanto isso, mostra "Pagamento em processamento" por até 10 minutos e depois volta para "em aberto" com orientação. |
| RN-14 | O pagamento com cartão usa a tokenização do gateway (SDK ou página do gateway). Número do cartão e CVV nunca trafegam pelo BFF nem são guardados pela Abby. |
| RN-15 | Do cartão salvo, guarda-se apenas o token do gateway, a bandeira, os 4 últimos dígitos e a validade. |
| RN-14a | O pagamento avulso com cartão usa `Pagar via Cartão Checkout` do SGP (página do gateway). O app e o BFF **nunca** recebem o número nem o CVV do cartão. |
| RN-16 | Cartão avulso e recorrência são processados pelo **gateway integrado ao SGP, via API do SGP**. O gateway da Vips é a **Efí**: o app gera o `payment_token` **no aparelho** com a biblioteca da Efí (configurado como reutilizável para recorrência) e envia ao BFF só o token, a bandeira e os 4 últimos dígitos. O BFF repassa ao SGP (`Cartão de Crédito - Cadastrar` com `payment_token`). Se o SGP recusar o cadastro sem número/CVV, a recorrência pelo app não é liberada (fallback: página do gateway). Um cartão por contrato. Quando cobrar e quantas vezes tentar de novo seguem a configuração do SGP. O app mostra o status que o SGP devolve e envia push ao assinante quando a cobrança falha, orientando o pagamento por Pix/boleto. |
| RN-17 | O cancelamento da recorrência vale para as faturas ainda não processadas; a fatura em processamento não é afetada. |
| RN-18 | Fatura com pagamento parcial, acordo ou negociação: exibir conforme o SGP e não permitir pagamento pelo app quando o SGP marcar a fatura como bloqueada para pagamento. |

## Documentos (RN-20 a RN-29)

| ID | Regra |
|---|---|
| RN-20 | As notas fiscais exibidas são as **notas modelo 21** emitidas pelo SGP (a Vip's não emite NFCom, então **não há XML**: só PDF). O app exibe as notas do contrato dos últimos 12 meses, sem as canceladas. **[confirmar período]** |
| RN-21 | Os documentos contratuais são gerados pelo SGP a partir dos modelos dele, e o app não altera o conteúdo. O app expõe uma **lista fechada**: contrato, termo de adesão e termo de comodato (`URA › Contrato – Imprimir`). O termo de adesão chega como HTML e é **convertido em texto** no BFF. O termo de cancelamento, de fidelidade, de privacidade e o aceite web **não são expostos**. Termos aditivos dependem das assinaturas eletrônicas (RN-23), **adiadas**. |
| RN-22 | Um termo pendente de assinatura não bloqueia o uso do app, mas fica em destaque na home até ser assinado ou expirar. |
| RN-23 | **[v1: feita na Central do SGP, sem status no app (2026-12-15)]** A API de assinaturas exige a senha da central do cliente (docs/08); por isso o app só leva o cliente à tela de assinaturas da Central (`central.assinaturasUrl` do tenant), onde ele entra só com CPF/CNPJ (a Central web da Vip's não pede senha), assina e vê o PDF assinado. O app não sabe se há termo pendente nem se foi assinado (RN-22 não é atendida). Desenho original, para quando houver variante com token+app: a assinatura eletrônica usa o **módulo nativo do SGP**: o app lista as assinaturas (`Assinaturas - Listar`), abre a `url_assinatura` num navegador dentro do app e, quando a situação for "Finalizado", exibe o PDF assinado. As evidências da assinatura ficam no SGP. O BFF registra só o complemento (data/hora em que foi aberta no app, ID do aparelho, versão do app). Termos de aceite simples usam `Termo de Aceite › Exibir/Aceitar`. |

## Conexão e teste de velocidade (RN-30 a RN-39)

| ID | Regra |
|---|---|
| RN-30 | O status da conexão vem da sessão PPPoE/IPoE no SGP. **[validar no spike]** Como alternativa, usa-se o último inform da CPE no ACS. |
| RN-31 | A exclusão dos dados do app remove aparelhos, tokens de push, preferências e histórico de testes. Dados fiscais e contratuais seguem a retenção legal no SGP. O histórico do chat **não** é apagado: fica no AbbyChat como registro de atendimento (decisão do controlador, 2026-12-09) e a tela informa isso. A exclusão não apaga os bloqueios de segurança do OTP (RN-01). |
| RN-32 | O teste no celular usa o servidor de teste do tenant (dentro do AS do provedor), por padrão com 10 s de download, 10 s de upload e múltiplas conexões. |
| RN-33 | O teste na CPE só é oferecido se o modelo constar como compatível com o diagnóstico TR-143. No máximo 3 testes na CPE por contrato por hora. |
| RN-34 | Se o celular estiver em dados móveis, o teste roda, mas o resultado recebe a marcação "não representa sua conexão de fibra" e não entra nas métricas do contrato. |
| RN-35 | O histórico de testes fica guardado por 12 meses. |

## Wi-Fi (RN-40 a RN-49)

| ID | Regra |
|---|---|
| RN-40 | A configuração exibida é sempre lida da CPE no momento em que a tela abre, com cache de no máximo 5 minutos. |
| RN-41 | O formulário do app edita os SSIDs conforme a CPE já está configurada (único ou separado). O modo da rede (único ↔ separado) **não** é alterado pelo app nem pelo agente de IA; isso fica com o suporte técnico. |
| RN-42 | SSID: de 1 a 32 caracteres, sem caracteres de controle. Senha: de 8 a 63 caracteres; o app recusa senhas da lista de senhas comuns e senhas iguais ao SSID. |
| RN-43 | A segurança fica no mínimo em WPA2-PSK (AES). Se a CPE permitir, usar WPA2/WPA3 misto. Redes abertas não são permitidas. |
| RN-44 | A alteração vai para a fila do ACS. Status: *aplicada* (confirmada pela CPE), *pendente* (CPE offline, aplica no próximo inform, expira em 24 h) ou *falhou*. |
| RN-45 | MACs de dispositivos aparecem com os 3 primeiros octetos mascarados, a menos que o próprio assinante peça para revelar. |
| RN-46 | CPE fora do ACS: a solicitação abre um atendimento no AbbyChat com a categoria "Alteração de Wi-Fi". A nova senha **não** vai no chat; o técnico ou atendente combina a troca por um canal seguro ou presencialmente. |
| RN-47 | Auditoria do Wi-Fi: quem alterou, contrato, CPE (serial), campos alterados, valor anterior do SSID, data/hora, origem (app/atendente) e resultado. A **senha nunca entra no log** (registra-se só "senha alterada"). |
| RN-48 | No máximo 5 alterações de Wi-Fi por contrato a cada 24 h, somando o formulário e o agente de IA. |
| RN-49 | **Agente de IA de Wi-Fi** (no chat do app, via AbbyChat): (a) só atua em CPE no ACS e com contrato ativo ou suspenso; (b) usa as mesmas ferramentas e validações do BFF (RN-42 a RN-48), sem acesso direto ao ACS; (c) antes de aplicar qualquer mudança, mostra um resumo e exige a confirmação explícita do assinante ("Confirmar" no app); (d) **a senha nova nunca é digitada no chat** — o agente abre um formulário seguro do app (deep link), e o histórico da conversa registra só "senha alterada"; (e) a lista de operações permitidas é fixa (*allowlist*): **alterar SSID, alterar senha e listar dispositivos conectados**; qualquer outro pedido vai para um atendente humano; (f) a auditoria registra a origem "agente IA" e o ID da conversa. |

## Atendimento (RN-50 a RN-59)

| ID | Regra |
|---|---|
| RN-50 | As conversas do app entram no AbbyChat como canal "app", com a mesma prioridade do WhatsApp. |
| RN-51 | Anexos de até 10 MB em imagem, PDF e áudio (m4a/ogg); áudio de até 3 minutos. |
| RN-52 | A conversa já chega ao AbbyChat com CPF, contrato, situação financeira e status da conexão. |
| RN-53 | Chamados técnicos e reclamações são abertos pela IA/atendente do AbbyChat, que cria a OS no SGP. O app não cria OS diretamente. |

## Notificações (RN-60 a RN-69)

| ID | Regra |
|---|---|
| RN-60 | O push de "fatura gerada" sai quando o SGP disponibiliza a fatura. |
| RN-61 | Lembretes de vencimento em D-3 e D0, apenas para faturas em aberto e sem recorrência ativa. D-3 e D0, uma varredura diária às 9h (Brasília), confirmado em 2026-12-11. A condição "sem recorrência ativa" só vale quando o cartão recorrente existir; até lá todo assinante com fatura aberta recebe. |
| RN-62 | Avisos de manutenção ou falha massiva são segmentados por região/POP/OLT/caixa, conforme o cadastro do contrato. A fonte da verdade é o **módulo de Manutenção do SGP** (escopo por POP, NAS, AP, fonte, switch, OLT, PON ou CTO). O painel do AbbyChat cadastra e edita pela API do SGP (RN-80); o app exibe os avisos do SGP (`Avisos - Listar`). O push é segmentado pelo mapa contrato → ONU → PON/CTO, mantido em cache no BFF. |
| RN-63 | Notificações financeiras e de segurança não podem ser desativadas; as de marketing ou avisos gerais podem. |

## White-label (RN-70 a RN-79)

| ID | Regra |
|---|---|
| RN-70 | Cada tenant tem o próprio build (bundle id / applicationId) publicado na conta de desenvolvedor do tenant. Ver ADR-0004. |
| RN-71 | Toda requisição ao BFF leva o tenant resolvido pelo app e validado no token. Tenant do token ≠ tenant da requisição → 403 e alerta. |
| RN-72 | Módulo desligado no tenant some da interface e retorna 404 na API. |

## Painel de gestão no AbbyChat (RN-80 a RN-89)

| ID | Regra |
|---|---|
| RN-80 | A gestão do app é feita dentro do AbbyChat pelos perfis **Admin** e **Supervisor** já existentes. O app não tem painel próprio. |
| RN-81 | As permissões do módulo "App do Assinante" **seguem o modelo do AbbyChat**, que hoje é por `role` do usuário (`admin`, `supervisor`, `agent`, `developer`) com checagens nas rotas; **não existe registro de permissões**. Ver os dados do assinante: `admin` e `supervisor`. Revogar aparelhos: só `admin`. O AbbyChat trata `developer` como `admin` e envia usuário e perfil ao BFF, que **revalida** a regra de cada ação (e confia no AbbyChat como um todo: a identidade vem de lá). |
| RN-82 | Toda ação feita no painel fica registrada (usuário do AbbyChat, ação, alvo, data/hora). |
| RN-83 | Notificação em massa exige uma prévia com o número de destinatários e uma confirmação; no máximo 1 envio em massa de marketing por semana por tenant. |
| RN-84 | Marca, ícone e nome do app são definidos na compilação (RN-70) e não podem ser alterados pelo painel. |
