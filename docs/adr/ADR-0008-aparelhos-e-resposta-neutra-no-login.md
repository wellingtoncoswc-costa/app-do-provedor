# ADR-0008 — Registro de aparelhos, revogação imediata e resposta neutra no login

- **Status**: Aceito
- **Data**: 2026-12-09

## Contexto
- RN-06 limita a 5 aparelhos por documento e RF-008 deixa o assinante revogá-los, mas as sessões eram só refresh tokens soltos, sem registro por documento.
- O access token JWT (15 min) é *stateless*: revogar só o refresh deixaria o aparelho com acesso até 15 minutos.
- RN-02 pede a mesma resposta para documento inexistente, mas `/auth/iniciar` só devolvia contatos mascarados para clientes reais, o que confirmava quem é cliente.

## Decisão
1. **Registro por documento** no `KeyValueStore`: lista `{fam, dev, nome, criado_em, ultimo_uso}`. O mesmo aparelho reaproveita a vaga; passando de 5, o mais antigo é revogado.
2. **Revogação imediata:** o JWT carrega `fam` e a dependência `sessao` consulta se a família foi revogada (uma leitura no Redis por requisição). Revogar o aparelho atual equivale a sair.
3. **API:** `GET /v1/conta/aparelhos` e `DELETE /v1/conta/aparelhos/{id}`; `nome_dispositivo` opcional no `verificar`.
4. **Resposta neutra:** CPF sem cadastro recebe 1 ou 2 contatos falsos, estáveis (HMAC do documento com o segredo do BFF). O envio não envia nada e a verificação nunca valida, mas as tentativas e os bloqueios contam como no caso real.
5. **Limites pensados para CGNAT.** A Vip's usa CGNAT: muitos assinantes dividem o mesmo IP público, então o limite por IP é só anti-inundação e alto (`iniciar` 300 e `enviar-codigo` 60 por 15 min, configuráveis por `BFF_LIMITE_IP_*`). A proteção de custo e de spam é o **teto global de envios de OTP por tenant** (500/hora, `BFF_LIMITE_GLOBAL_ENVIOS_HORA`), além dos 3 envios por documento a cada 15 min. O IP é guardado só como hash e vem de um header configurável (`BFF_IP_HEADER`, definido pelo Nginx na T4). Sem limite por documento em `iniciar`, para ninguém travar o login de outra pessoa. Passando de qualquer limite: 429 `LIMITE_DE_TENTATIVAS` com `Retry-After`; o teto global registra um aviso por janela, sem dado pessoal.
6. **Sem captcha** nesta etapa.

## Consequências
- (+) RN-06 e RF-008 valem de verdade, e a revogação é imediata.
- (+) CPF sem cadastro é indistinguível pela forma da resposta e pelo comportamento (testado).
- (−) Leitura e gravação da lista de aparelhos não são atômicas: dois logins simultâneos do mesmo documento podem passar de 5 por um instante.
- (−) Uma leitura extra no Redis por requisição autenticada.
- (−) Quem espera um código de um CPF sem cadastro não recebe nada (o texto "Se houver cadastro, enviaremos o código" cobre isso).
- (−) O teto global é um disjuntor: se for atingido (ataque ou pico legítimo), **ninguém** consegue pedir código até a janela de 1 h virar. Os valores são palpites e precisam ser ajustados com o volume real de logins.
- (−) Cliente real sem nenhum contato cadastrado recebe lista vazia, enquanto CPF falso recebe contatos (canal lateral raro; esse cliente não consegue entrar de qualquer forma).
- App: a linha "Aparelhos com acesso à conta" (tela 15 do design) abre a tela `aparelhos.tsx`, que segue o padrão visual da lista da tela 12; o app envia `nome_dispositivo` (via `expo-device`) no login.
