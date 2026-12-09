# ADR-0009 — Chat do app: sinal em tempo real e histórico no AbbyChat

- **Status**: Aceito
- **Data**: 2026-12-09

## Contexto
O chat do app é um canal do AbbyChat (ADR-0003). O app precisa saber na hora quando chega uma resposta da IA ou de um atendente, mas o BFF roda com 2 processos e o AbbyChat não tem entrega em tempo real para o cliente (o webchat usa polling).

## Decisão
1. **Notify-then-pull.** O AbbyChat só **sinaliza** o BFF (`POST /internal/chat/saida`, sem texto); o BFF repassa `{"tipo":"nova_mensagem"}` por WebSocket; o app **busca o histórico** (`GET /v1/chat/mensagens?apos=`). O texto de conversa nunca passa por callback, Redis nem WebSocket, e os ids são sempre os do AbbyChat (sem duplicata nem perda; o app se recupera ao reconectar).
2. **O BFF não guarda mensagens.** A fonte é o AbbyChat; o BFF só valida a sessão, aplica o piloto e o limite (15 mensagens/min por documento) e repassa.
3. **Redis pub/sub** entre os processos (canal `chat:<tenant>:<sha256(documento)>`; só o hash vai ao Redis). Em memória nos testes.
4. **WebSocket autenticado no primeiro frame** (`{"tipo":"auth","token":...}`, até 5 s), não na URL (cairia em logs). Valida o access token e se o aparelho não foi revogado; **fecha com 4401 no vencimento do token** (o app renova e reconecta) e com 4403 se o documento está fora do piloto.
5. **Piloto por CPF** (`BFF_CHAT_DOCUMENTOS_PILOTO`) e chat desligado por padrão.
6. **Isolamento:** o documento vem **sempre da sessão**, nunca do corpo. `/internal/` é bloqueado no Nginx público (404): o sinal só chega pela rede interna `abby-app-otp`, com chave própria.

## Consequências
- (+) Superfície pequena e sem dado de conversa em trânsito além do histórico.
- (+) Se o BFF cair, a mensagem fica no AbbyChat; ao reconectar, o app a recupera.
- (−) Uma requisição a mais por mensagem recebida (a busca do histórico).
- (−) Sinais publicados com nenhum WebSocket conectado se perdem; é o histórico que garante a consistência.
- (−) Não há limite de conexões WebSocket simultâneas por documento (candidato a ajuste se houver abuso).
