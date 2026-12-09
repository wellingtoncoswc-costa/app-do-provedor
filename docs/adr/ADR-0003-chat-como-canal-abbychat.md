# ADR-0003 — Chat do app como canal nativo do AbbyChat

- **Status**: Aceito
- **Data**: 2026-12-09

## Contexto
O atendimento já é feito no AbbyChat (IA + humanos, NPS, SLA). Um chat separado dividiria a operação.

## Decisão
O chat do app é um **novo canal "app"** no AbbyChat. O BFF faz a ponte (autentica o assinante e injeta CPF/contrato), e o app conversa com o BFF via WebSocket. Chamados técnicos são abertos pelo AbbyChat no SGP; OTP de login também sai pelo AbbyChat (WhatsApp).

## Consequências
- (+) Mesma fila, IA, métricas e histórico; o atendente vê o contexto completo.
- (+) Resolve os chamados técnicos sem integração extra com o SGP.
- (−) Exige criar no AbbyChat uma abstração de canal não-WhatsApp (verificar no spike).
- (−) Indisponibilidade do AbbyChat afeta chat e OTP. Mitigação: SMS como alternativa para o OTP.
