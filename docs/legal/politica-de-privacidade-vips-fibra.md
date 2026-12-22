# Política de Privacidade do app Vip's Fibra Cliente

> **Rascunho para revisão.** Os trechos entre colchetes e em CAIXA ALTA, como `[RAZÃO SOCIAL DA VIPS FIBRA]`, precisam ser preenchidos antes da publicação em https://www.vipsfibra.com.br/politica, o endereço que será informado à Google Play e à App Store. Apague este aviso ao publicar.

Última atualização: [DATA DE VIGÊNCIA]

Esta política está disponível em https://www.vipsfibra.com.br/politica.

Esta política explica quais dados pessoais o aplicativo **Vip's Fibra Cliente** usa, para que, com quem eles são compartilhados, por quanto tempo ficam guardados e como você pode exercer os seus direitos. Ela segue a Lei Geral de Proteção de Dados Pessoais (LGPD, Lei nº 13.709/2018).

O app é um canal de atendimento para quem já é assinante da Vip's Fibra. Ele não substitui o seu contrato de prestação de serviço nem a política de privacidade geral da empresa, que continuam valendo para o restante da relação com a Vip's Fibra.

## 1. Quem trata os seus dados

**Controladora** (quem decide como os dados são usados):
[RAZÃO SOCIAL DA VIPS FIBRA], nome fantasia Vip's Fibra, CNPJ 08.925.196/0001-37, com sede em [ENDEREÇO COMPLETO DA VIPS FIBRA].

**Encarregado pelo tratamento de dados pessoais (DPO):**
Adielson Santos Paula, e-mail contato@vipsfibra.com.br.

## 2. Quais dados o app usa

O app só usa dados necessários para o atendimento. Ele **não** tem anúncios, **não** usa ferramentas de análise de comportamento (analytics) e **não** vende dados.

### 2.1 Dados de identificação e cadastro
- **CPF ou CNPJ do titular do contrato**, informado por você para entrar no app.
- **Nome, contratos e situação de cada contrato**, consultados no sistema de gestão da Vip's Fibra (ERP SGP).
- **Telefone e e-mail cadastrados no contrato**, usados para enviar o código de acesso. O app mostra esses contatos de forma parcial (mascarada).

### 2.2 Dados de acesso e segurança
- **Código de acesso de 6 dígitos**, enviado por WhatsApp ou e-mail. O código vale por 5 minutos e não é guardado em texto: o servidor guarda só uma versão cifrada (hash) enquanto ele vale.
- **Identificador do aparelho**, criado pelo próprio app, e o **nome/modelo do aparelho** (por exemplo, "Samsung Galaxy A14"), para listar os aparelhos com acesso à sua conta e permitir desconectá-los.
- **Tokens de sessão**, que mantêm você conectado. No celular, eles ficam no armazenamento seguro do sistema (Keychain no iOS, Keystore no Android).
- **Endereço IP**, usado para limitar tentativas de acesso e proteger contra abusos. Para esse controle, o app guarda o IP só de forma cifrada (hash). Os registros de acesso ao app (data, hora e IP) ficam guardados por 6 meses, como exige o Marco Civil da Internet (Lei nº 12.965/2014, art. 15).
- **Biometria (digital ou rosto):** se você ativar "Entrar com biometria", a verificação é feita pelo próprio sistema do celular. **O app e a Vip's Fibra não recebem nem guardam a sua digital ou a imagem do seu rosto.**

### 2.3 Dados financeiros e de contrato
- **Faturas** (valores, vencimentos, situação), **código Pix** gerado para pagamento, **notas fiscais**, **contrato**, **termo de adesão** e **termo de comodato**, consultados no ERP SGP e exibidos para você. O app não altera esses documentos.
- **Pagamento com cartão e assinatura de termos** são feitos na **Central do Assinante** da Vip's Fibra, que o app abre no navegador. **O app não recebe nem guarda dados de cartão.** Os dados informados nessa página são tratados pelo sistema da Central e pelo meio de pagamento.
- **Situação da conexão** do seu contrato (por exemplo, se está ativa), consultada no ERP SGP.

### 2.4 Teste de velocidade e análise do Wi-Fi
- Quando você faz um teste, o app guarda **velocidade de download e upload, latência, variação (jitter), data e hora** e, se você informar, o **nome do cômodo** (por exemplo, "Quarto").
- No **Android**, o app também lê a **força do sinal do Wi-Fi e a faixa de frequência** (2,4 ou 5 GHz) no momento do teste.
- O app verifica se o celular está no Wi-Fi ou nos dados móveis, porque o teste só vale no Wi-Fi. Esse tipo de rede não é enviado ao servidor.

### 2.5 Chat com o atendimento
- **Mensagens de texto, fotos, PDFs e áudios** que você envia ou recebe no chat do app, junto com a data e a hora.
- O chat é atendido pela plataforma de atendimento da Vip's Fibra, por **atendentes** e por um **assistente de inteligência artificial** da Anthropic. As mensagens podem ser lidas e respondidas por esse assistente, e os áudios podem ser transcritos automaticamente em texto, para que o atendimento entenda e responda o seu pedido. [CONFIRMAR O FORNECEDOR DA TRANSCRIÇÃO DE ÁUDIO]
- Fotos e PDFs que você abre no chat ficam guardados temporariamente no celular para exibição.

### 2.6 Notificações
- **Token de notificação** do aparelho, fornecido pelo Google (Android) ou pela Apple (iOS), para enviar avisos ao seu celular.
- **Central de notificações:** os avisos enviados para você (por exemplo, fatura gerada, vencimento próximo, nova resposta no chat) e quais você já leu.
- **Preferências de notificação.** Avisos financeiros, de segurança e do chat são essenciais ao serviço. Avisos gerais e ofertas podem ser desligados por você a qualquer momento em Conta › Preferências de notificação.

### 2.7 Registros de erro
[REMOVER ESTE ITEM SE A FERRAMENTA DE REGISTRO DE ERROS NÃO FOR ATIVADA] O servidor do app pode enviar registros de erro a uma ferramenta de monitoramento (Sentry), configurada para não receber CPF, conteúdo de mensagens, códigos de acesso, endereço IP nem outros dados pessoais.

## 3. Permissões do celular

O app pede cada permissão só quando você usa a função que precisa dela. Você pode negar ou retirar a permissão a qualquer momento nas configurações do celular. Sem ela, apenas aquela função deixa de funcionar.

- **Notificações:** para enviar os avisos descritos no item 2.6.
- **Câmera e fotos/galeria:** para tirar ou escolher uma foto e enviá-la no chat. O app só acessa as fotos que você escolher.
- **Microfone:** para gravar mensagens de voz no chat. O app só grava depois que você toca em gravar e para quando você encerra ou envia o áudio (no máximo 3 minutos).
- **Arquivos:** para escolher um PDF e enviá-lo no chat.
- **Localização (somente Android):** o Android só permite ler a força do sinal do Wi-Fi com a localização liberada. **O app não lê, não envia e não guarda a sua localização.**
- **Biometria (Face ID ou digital):** para entrar no app sem digitar o código, se você ativar. Veja o item 2.2.

## 4. Para que usamos os dados e com qual base legal

- **Permitir o seu acesso e identificar o titular do contrato** (CPF/CNPJ, contatos, código de acesso, aparelho): execução do contrato (art. 7º, V, da LGPD).
- **Mostrar faturas, gerar o código Pix e exibir notas fiscais e documentos do contrato:** execução do contrato (art. 7º, V) e cumprimento de obrigação legal, no caso de documentos fiscais (art. 7º, II).
- **Atendimento pelo chat, inclusive com o assistente de inteligência artificial:** execução do contrato (art. 7º, V).
- **Guardar o histórico das conversas como registro de atendimento:** cumprimento de obrigação legal e regulatória (art. 7º, II), porque a Anatel exige que a prestadora mantenha o histórico das demandas do consumidor, e exercício regular de direitos (art. 7º, VI).
- **Teste de velocidade e análise do Wi-Fi, com histórico:** execução do contrato (art. 7º, V), para ajudar você e a equipe técnica a avaliar a qualidade da conexão.
- **Avisos financeiros, de segurança e do chat:** execução do contrato (art. 7º, V).
- **Avisos gerais e ofertas:** legítimo interesse (art. 7º, IX), com a opção de desligar a qualquer momento nas preferências do app.
- **Segurança, prevenção de fraudes e de abusos** (limite de tentativas, IP cifrado, controle de aparelhos): legítimo interesse (art. 7º, IX).
- **Guarda dos registros de acesso ao app:** cumprimento de obrigação legal (art. 7º, II; Marco Civil da Internet, art. 15).
- **Leitura do sinal do Wi-Fi com a permissão de localização no Android:** consentimento (art. 7º, I), dado quando você permite o acesso no celular.

## 5. Com quem compartilhamos

A Vip's Fibra não vende nem aluga os seus dados. Eles são compartilhados apenas com:

- **Empresas de tecnologia contratadas pela Vip's Fibra** para desenvolver, hospedar e manter o app e a plataforma de atendimento. Elas tratam os dados só para esse fim e seguindo as instruções da Vip's Fibra.
- **TSMX**, fornecedora do ERP SGP, sistema de gestão onde ficam o seu cadastro, contratos, faturas e documentos.
- **Meta (WhatsApp)**, para enviar o código de acesso, quando você escolhe receber por WhatsApp.
- **Provedor de e-mail** da Vip's Fibra (Titan), para enviar o código de acesso, quando você escolhe receber por e-mail.
- **Expo, Google (Firebase Cloud Messaging) e Apple (Apple Push Notification service)**, para entregar as notificações ao seu celular. Recebem o token do aparelho e o texto do aviso.
- **Anthropic**, fornecedora da inteligência artificial do assistente do chat.
- **[CONFIRMAR O FORNECEDOR DA TRANSCRIÇÃO DE ÁUDIO]**, para transcrever os áudios do chat.
- [REMOVER SE NÃO FOR ATIVADO] **Sentry**, para registros de erro sem dados pessoais (item 2.7).
- **Autoridades públicas**, quando houver obrigação legal ou ordem judicial.

## 6. Transferência internacional

Alguns desses fornecedores (Meta, Expo, Google, Apple, Anthropic e [CONFIRMAR O FORNECEDOR DA TRANSCRIÇÃO DE ÁUDIO]) podem tratar dados em servidores fora do Brasil. Nesses casos, a transferência ocorre para executar o serviço que você contratou e com fornecedores que adotam garantias de proteção de dados, conforme o art. 33 da LGPD.

## 7. Por quanto tempo guardamos

- **Código de acesso:** 5 minutos.
- **Sessão e lista de aparelhos:** até 90 dias sem uso, ou até você sair, desconectar o aparelho ou excluir os dados do app.
- **Token e central de notificações:** até 90 dias; a central guarda no máximo os 50 avisos mais recentes.
- **Histórico de testes de velocidade:** 12 meses, com no máximo os 200 testes mais recentes por contrato.
- **Fotos e PDFs baixados no celular:** até você excluir os dados do app ou desinstalá-lo.
- **Conversas do chat:** guardadas como registro de atendimento por, no mínimo, 3 anos depois da conclusão de cada atendimento, como exige o Regulamento Geral de Direitos do Consumidor de Serviços de Telecomunicações (Resolução Anatel nº 765/2023, art. 11, § 2º, I).
- **Registros de acesso ao app (data, hora e IP):** 6 meses (Marco Civil da Internet, art. 15).
- **Faturas, notas fiscais e documentos do contrato:** ficam no sistema de gestão da Vip's Fibra pelo prazo exigido pela legislação fiscal e contratual.

Terminado o prazo, os dados são apagados ou anonimizados, exceto quando a lei exigir guardá-los por mais tempo.

## 8. Como protegemos os seus dados

- Toda comunicação entre o app e o servidor é criptografada (HTTPS/TLS).
- O acesso exige um código enviado ao contato cadastrado no contrato, porque o CPF sozinho não é segredo.
- Os tokens de sessão ficam no armazenamento seguro do celular e podem ser revogados na hora pela lista de aparelhos.
- O app só mostra dados do contrato vinculado ao documento que entrou.
- O código de acesso e o IP não são guardados em texto.
- Arquivos enviados no chat têm o tipo conferido pelo conteúdo e limite de tamanho, e só o dono da conversa consegue baixá-los.
- O acesso da equipe aos dados é restrito a quem precisa deles para o atendimento.

Nenhum sistema é totalmente imune a incidentes. Se ocorrer um incidente de segurança que possa causar risco ou dano relevante a você, a Vip's Fibra comunicará você e a Autoridade Nacional de Proteção de Dados (ANPD), conforme a LGPD.

## 9. Excluir os dados do app

Você pode apagar os dados do app a qualquer momento, **sem cancelar o seu contrato**:

1. No app, abra **Conta › Privacidade › Excluir dados do app**.
2. Toque em **Excluir meus dados** e confirme.

**O que é apagado:** todos os aparelhos com acesso à sua conta (todos são desconectados), as sessões, os tokens e a central de notificações, as preferências de notificação, o histórico de testes de velocidade e, no celular, a sessão, o identificador do aparelho, o contrato escolhido, a biometria e as fotos e PDFs baixados do chat.

**O que continua:**
- O seu contrato, as faturas e os documentos, que ficam no sistema de gestão da Vip's Fibra.
- Dados fiscais e contratuais, pelo prazo previsto em lei.
- As **conversas do chat**, guardadas como registro de atendimento pelo prazo mínimo de 3 anos exigido pela Anatel (item 7). Depois desse prazo, você pode pedir a exclusão delas. Durante o prazo, você pode pedir uma cópia do histórico, que a Vip's Fibra envia em até 5 dias corridos (Resolução Anatel nº 765/2023, art. 11, § 2º, II).
- Os registros de acesso ao app, pelos 6 meses exigidos pelo Marco Civil da Internet.

Você também pode pedir a exclusão dos seus dados sem usar o app, pelo atendimento em https://www.vipsfibra.com.br/webchat ou pelo e-mail contato@vipsfibra.com.br, informando o CPF ou CNPJ do titular.

Depois da exclusão, você pode entrar de novo no app quando quiser, com um novo código de acesso.

## 10. Seus direitos

Pela LGPD, você pode pedir à Vip's Fibra, a qualquer momento:
- confirmação de que tratamos os seus dados e acesso a eles;
- correção de dados incompletos, inexatos ou desatualizados;
- anonimização, bloqueio ou eliminação de dados desnecessários, excessivos ou tratados em desconformidade com a lei;
- portabilidade dos dados a outro fornecedor;
- eliminação dos dados tratados com base no seu consentimento;
- informação sobre com quem os seus dados são compartilhados;
- informação sobre a possibilidade de não dar consentimento e as consequências disso;
- revogação do consentimento;
- revisão de decisões tomadas unicamente com base em tratamento automatizado.

Para exercer esses direitos, escreva para **contato@vipsfibra.com.br** ou fale com o atendimento em https://www.vipsfibra.com.br/webchat. Para a sua segurança, podemos pedir informações que confirmem que você é o titular. Os pedidos são gratuitos.

Prazos de resposta (LGPD, arts. 18 e 19):
- **Confirmação de que tratamos os seus dados e acesso a eles:** de forma simplificada, imediatamente; ou por declaração completa, com a origem dos dados, os critérios e a finalidade, em até 15 dias contados do seu pedido.
- **Demais pedidos:** a providência é tomada de imediato. Quando não for possível, a Vip's Fibra responde explicando o motivo.

Você também pode apresentar reclamação à Autoridade Nacional de Proteção de Dados (ANPD), em gov.br/anpd.

## 11. Crianças e adolescentes

O app é destinado aos titulares de contratos com a Vip's Fibra, que são maiores de idade ou empresas. Ele não é direcionado a crianças nem a adolescentes, e a Vip's Fibra não coleta intencionalmente dados de menores de 18 anos pelo app.

## 12. Alterações desta política

Esta política pode ser atualizada quando o app ganhar novas funções ou quando a lei mudar. A data da última atualização fica no início do texto. Se a mudança for relevante, avisaremos pelo app.

## 13. Contato

[RAZÃO SOCIAL DA VIPS FIBRA] (Vip's Fibra)
[ENDEREÇO COMPLETO DA VIPS FIBRA]
CNPJ 08.925.196/0001-37
Encarregado de dados: Adielson Santos Paula, contato@vipsfibra.com.br
Atendimento: https://www.vipsfibra.com.br/webchat
