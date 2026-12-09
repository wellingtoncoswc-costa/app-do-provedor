# ADR-0010 — Exclusão dos dados do app (RF-009, RN-31)

- **Status**: Aceito
- **Data**: 2026-12-09

## Contexto
O RF-009 pede que o assinante apague os dados do app, "sem afetar o contrato", e as lojas esperam a exclusão iniciada dentro do app. O RN-31 lista aparelhos, tokens de push, preferências e histórico de testes, mas **não o histórico do chat**. Ao olhar o código, achamos que o registro do *refresh token* guarda o **CPF em texto** por até 90 dias e que, ao revogar um aparelho, ele era só marcado como revogado, não apagado.

## Decisão
1. `DELETE /v1/conta/dados` (sessão obrigatória, 204): revoga **todos** os aparelhos do documento, **apaga** os refresh tokens deles e o registro de aparelhos. A sessão morre na hora (o access token é recusado pela família revogada).
2. **Índice família → refresh** (`refresh-de:<família>`): permite apagar o refresh (que tem o CPF) em qualquer revogação, não só na exclusão: RF-008 (revogar aparelho) e RN-06 (expulsão do mais antigo) também passam a apagar de verdade.
3. **O que NÃO é apagado:** os bloqueios de segurança do OTP (`bloqueio`, `tentativas`, `envios`; RN-01), para a exclusão não servir de atalho contra o bloqueio; e o **histórico do chat** no AbbyChat, que fica como **registro de atendimento**, como o do WhatsApp. Decisão do controlador (Wellington, 2026-12-09); a tela informa isso e indica falar com a Vip's Fibra para pedir a exclusão das conversas.
4. No app, a limpeza local (`limparDadosLocais`) apaga sessão, ID do aparelho, contrato escolhido e biometria **depois** da resposta do servidor; erro de rede ou 5xx **não** limpa nada (o assinante tenta de novo); 401 (sessão já inválida) segue limpando.
5. O SGP e o contrato não são tocados. O assinante pode entrar de novo quando quiser.
6. Log: uma linha sem CPF (`tenant` e número de aparelhos).

## Consequências
- (+) A exclusão apaga de fato os dados de sessão; a revogação normal também deixa de reter o CPF por 90 dias.
- (−) Refresh tokens **criados antes** desta mudança não têm o índice e só expiram sozinhos (até 90 dias). Em produção não havia assinantes reais.
- (−) O chat continua no AbbyChat: o pedido de exclusão das conversas é manual, pela Vip's Fibra, e **precisa estar descrito na política de privacidade**.
- (−) Quando entrarem push (T6c), preferências e histórico de testes (T8), **cada um precisa ser incluído** em `excluir_dados` (RN-31); isso está no checklist do PR de cada um.
- (−) A confirmação é um diálogo, sem novo OTP: quem tem a sessão aberta pode apagar os dados do app (o dano é reentrar com o código).
