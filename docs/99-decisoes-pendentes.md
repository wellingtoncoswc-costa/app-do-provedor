# 99 — Decisões Pendentes

O escopo só fecha quando os itens **bloqueantes** estiverem resolvidos.

| ID | Decisão | Por que importa | Recomendação da Abby | Bloqueia |
|---|---|---|---|---|
| P-01 | Login: CPF/CNPJ **com** OTP? | A resposta foi só "CPF/CNPJ". Sem segundo fator, quem souber o CPF vê contratos e troca o Wi-Fi do cliente. | CPF/CNPJ + OTP pelo WhatsApp (AbbyChat), SMS como alternativa; depois, biometria. | **Sim** |
| P-02 | Conta de publicação | A diretriz 4.2.6 da Apple rejeita app white-label enviado pelo fornecedor; o app precisa ser enviado pelo dono do conteúdo. | App da Vips publicado em conta Apple/Google **da Vips** (com D-U-N-S da Vips), e a Abby como administradora/desenvolvedora da conta. Ver ADR-0004. | **Sim** |
| P-03 | Gateway de cartão + recorrência | O gateway atual do SGP pode não ter cartão/recorrência via API. | Usar o mesmo gateway do Pix se ele suportar (Efí, Asaas, Pagar.me suportam); a baixa sempre vai ao SGP. | **Sim** (Fase 3) |
| P-04 | Qual "API gratuita" de assinatura | Planos gratuitos costumam limitar documentos/mês e o uso de API. Para ~4.000 assinantes, aditivos em massa estouram o limite. | Aceite eletrônico próprio com evidências (RN-23), juridicamente aceito entre particulares (MP 2.200-2/2001, art. 10, §2º) — **confirmar com advogado**. API externa só para casos que exijam mais. | Não (Fase 3) |
| P-05 | Resposta 21: "colocar um agente para fazer esta tarefa" | Não ficou claro. Entendi que o app lê a configuração da CPE e adapta o formulário (único/dual). Pode ser outra coisa (ex.: agente de IA do AbbyChat). | Ler da CPE e adaptar (RN-41). | Não |
| P-06 | Versões mínimas | A resposta 36 foi "Sim", sem versões. | Android 8.0+ e iOS 15.1+ (alinhado ao Expo atual). | Não |
| P-07 | Contrato suspenso: o que fica liberado? | Teste de velocidade e Wi-Fi fazem pouco sentido com a conexão suspensa. | Suspenso: faturas, pagamento, documentos e chat; Wi-Fi e speedtest desabilitados. | Não |
| P-08 | Origem dos avisos de manutenção/massiva | Quem cadastra e qual é a granularidade (cidade, POP, OLT, CTO)? | Cadastro pelo AbbyChat/NOC, por OLT/PON; integração futura com o Abby Map por CTO. | Não |
| P-09 | Nome do produto e da marca do app da Vips | Necessário para as lojas. | "Vips Fibra" na loja; "Abby Assinante" como nome interno do produto. | Não |
| P-10 | Modelo comercial Abby × Vips | Custos recorrentes: contas nas lojas, SMS, servidor, gateway. | Definir quem paga cada custo no contrato de licença. | Não |
