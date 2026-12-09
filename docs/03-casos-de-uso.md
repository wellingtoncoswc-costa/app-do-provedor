# 03 — Casos de Uso

Casos de uso principais da v1. Formato: ator, pré-condições, fluxo principal (FP), fluxos alternativos (FA) e de exceção (FE).

## UC-01 — Entrar no app

- **Ator**: Assinante
- **Pré**: App instalado; documento com contrato ativo ou suspenso.
- **FP**
  1. O assinante informa o CPF/CNPJ.
  2. O sistema valida o dígito (RN-02) e consulta o SGP.
  3. O sistema mostra os contatos cadastrados mascarados (ex.: `(73) 9****-1234`) para o assinante escolher onde receber o código.
  4. O sistema envia o OTP (WhatsApp via AbbyChat).
  5. O assinante digita o código; o sistema emite a sessão (access + refresh token).
  6. O sistema oferece ativar a biometria (RF-003).
  7. Se houver mais de um contrato, o assinante escolhe qual usar (UC-02); senão, vai para a home.
- **FA-1**: WhatsApp indisponível → o assinante escolhe outro contato (e-mail). Não há fallback automático nem SMS (ADR-0007).
- **FA-2**: Nenhum contato cadastrado → orientar o assinante a falar com o provedor (link para o WhatsApp do tenant).
- **FE-1**: Código errado 5 vezes → bloqueio de 15 minutos (RN-01).
- **FE-2**: Só contratos cancelados → mensagem do RF-005.

## UC-02 — Trocar de contrato
- **FP**: Home → seletor de contrato → escolher → o contexto é recarregado (RN-05).

## UC-03 — Pagar fatura com Pix

- **Pré**: Sessão válida; fatura em aberto.
- **FP**
  1. Na home, o assinante toca na fatura em destaque → "Pagar com Pix".
  2. O app mostra o QR e o botão "Copiar código".
  3. O assinante paga no app do banco.
  4. O gateway avisa o SGP (webhook); o BFF fica sabendo (webhook ou polling do SGP).
  5. O BFF envia push e atualiza a tela aberta: "Pagamento confirmado".
- **FA-1**: Fatura vencida → usar o Pix atualizado (RN-12).
- **FE-1**: Sem confirmação em 10 minutos → RN-13.

## UC-04 — Pagar com cartão / ativar recorrência

- **FP**
  1. "Pagar com cartão" → formulário do gateway (tokenização no próprio aparelho).
  2. O token vai para o BFF, que cria a cobrança no gateway para aquela fatura.
  3. Com o pagamento aprovado, a baixa é feita no SGP e o assinante recebe push.
  4. Opcional: marcar "Usar este cartão para pagar automaticamente" → recorrência ativada (RN-16).
- **FE-1**: Cartão recusado → mensagem do gateway, sem expor códigos internos.
- **FE-2**: 3D Secure exigido → fluxo de desafio do gateway.

## UC-05 — Baixar fatura, nota ou documento
- **FP**: Documentos → tipo → item → visualizar → compartilhar/baixar.

## UC-06 — Assinar termo aditivo

- **FP**
  1. A home mostra "Você tem 1 documento para assinar".
  2. O assinante abre o PDF e precisa rolar até o fim.
  3. Marca "Li e concordo" → confirma com biometria ou OTP.
  4. O BFF registra as evidências (RN-23), envia para a API de assinatura (P-04) e devolve o PDF assinado ao SGP.
  5. O app mostra o comprovante.

## UC-07 — Testar velocidade

- **FP**
  1. O app detecta a rede (Wi-Fi/banda ou dados móveis).
  2. Roda o teste no celular contra o servidor do tenant.
  3. Se a CPE for compatível, oferece "Testar também no roteador" → o BFF manda o ACS fazer o diagnóstico TR-143.
  4. Mostra o comparativo e uma orientação. Exemplo: "Seu roteador recebe 300 Mbps; seu celular, 80 Mbps. A diferença está no Wi-Fi. Veja dicas."
  5. O resultado fica no histórico (RN-35).
- **FA-1**: Em dados móveis → RN-34.
- **FA-2**: Resultado abaixo do plano mesmo na CPE → oferecer "Falar com o suporte", que abre o chat já com o teste anexado.

## UC-08 — Alterar o Wi-Fi

- **Pré**: CPE no ACS; contrato ativo.
- **FP**
  1. Wi-Fi → o BFF lê a configuração atual da CPE (RN-40).
  2. O formulário aparece conforme a configuração da CPE (RN-41).
  3. O assinante altera o SSID e/ou a senha; o app valida (RN-42).
  4. Confirmação com o aviso "os aparelhos serão desconectados".
  5. O BFF manda a tarefa ao ACS; o app acompanha o status (RN-44).
  6. Auditoria registrada (RN-47).
- **FA-1**: CPE offline → status *pendente*.
- **FA-2**: CPE fora do ACS → UC-09.

## UC-09 — Solicitar alteração de Wi-Fi (CPE sem ACS)
- **FP**: "Solicitar alteração" → o app abre o chat com a categoria pré-preenchida (RN-46) → a IA/atendente agenda ou orienta.

## UC-10 — Falar com o provedor (chat)
- **FP**: Chat → mensagem → a conversa entra no AbbyChat já com o contexto (RN-52) → IA responde ou transfere para humano → push quando houver resposta.

## UC-11 — Receber aviso de manutenção ou falha massiva
- **FP**: Admin/Supervisor cadastra o aviso com a área afetada no painel do AbbyChat (RF-081) → o BFF segmenta os contratos → push → banner na home até o fim do evento.

## UC-12 — Configurar o Wi-Fi com o agente de IA

- **Ator**: Assinante; agente de IA (AbbyChat)
- **Pré**: CPE no ACS; contrato ativo ou suspenso.
- **FP**
  1. No chat, o assinante pede, por exemplo: "quero mudar o nome do meu Wi-Fi" ou "quem está conectado na minha internet?".
  2. O agente lê a configuração atual (ferramenta `wifi.get` do BFF).
  3. O agente propõe a mudança e mostra um cartão de confirmação no app, com o antes e o depois.
  4. O assinante toca em "Confirmar".
  5. O agente chama `wifi.apply`; o BFF valida (RN-42 a RN-48), envia ao ACS e devolve o status.
  6. O agente informa o resultado; a auditoria registra a origem "agente IA" (RN-49).
- **FA-1**: A mudança precisa de senha nova → o agente envia um deep link que abre o formulário seguro (RF-048); a senha não passa pelo chat.
- **FA-2**: Listar dispositivos → o agente consulta `cpe.hosts` e responde, sem precisar de confirmação (só leitura).
- **FE-1**: Operação fora da *allowlist* (ex.: trocar canal ou separar as bandas) ou CPE fora do ACS → transferência para atendente humano.
- **FE-2**: O assinante não confirma em 10 minutos → a proposta expira.

## UC-13 — Gerenciar o app pelo AbbyChat
- **Ator**: Admin / Supervisor
- **FP**: AbbyChat → módulo "App do Assinante" → avisos, notificações, consultas por contrato, métricas, flags (conforme as permissões do AbbyChat, RN-81). Toda ação é auditada (RN-82).
