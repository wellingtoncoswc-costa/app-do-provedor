# ADR-0007 — OTP por WhatsApp (rota interna do AbbyChat) e e-mail (SMTP)

- **Status**: Aceito
- **Data**: 2026-12-09

## Contexto
O login (RN-01) envia um código de 6 dígitos. O plano previa WhatsApp pelo AbbyChat e SMS do SGP (`URA › SMS - Enviar`) como alternativa. Na investigação:
- Os 4 gateways de "SMS" do SGP da Vip's são todos `HTTP Genérico` (ganchos para outros sistemas), não um provedor de SMS. Não há SMS real.
- O caminho existente do AbbyChat para sistemas externos (`POST /sgp/disparos`) grava a mensagem inteira, com o código, em texto puro na fila (`whatsapp_dispatch_queue.message`/`payload`), sem rotina de limpeza.
- Nem o AbbyChat nem a API do SGP têm envio de e-mail.

## Decisão
1. **WhatsApp:** rota nova e interna no AbbyChat (`POST /internal/app-otp/send`, `X-App-Key`), que envia o template de Autenticação direto pelo provedor, sem fila e sem gravar o código. O BFF a chama pelo `AbbyChatOtpSender`.
2. **E-mail:** SMTP + STARTTLS direto do BFF (`SmtpOtpSender`, stdlib), com conta fornecida pelo tenant. Sem passar pelo AbbyChat.
3. O `RoteadorOtpSender` escolhe o canal pelo tipo do contato (telefone → WhatsApp; e-mail → SMTP). Canal não configurado → 422 `CANAL_NAO_SUPORTADO`; falha de entrega → 502 `OTP_INDISPONIVEL`.
4. **Sem SMS** e **sem fallback automático** entre canais: o assinante escolhe o contato.

## Consequências
- (+) O código nunca é gravado em fila, banco ou log; sai na hora (sem o intervalo de 5 s do worker).
- (+) Sem dependência nova no BFF.
- (−) Quem só tem contato que não seja celular/WhatsApp/e-mail não consegue entrar pelo app.
- (−) E-mail depende de conta SMTP e de SPF/DKIM do domínio remetente para não cair em spam.
- (−) Uma rota e uma credencial a mais no AbbyChat (`APP_OTP_API_KEY`), rotacionadas junto com o BFF.
