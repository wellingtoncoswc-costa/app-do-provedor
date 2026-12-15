# 08 — Análise de Integração com o SGP (TSMX)

Fonte: coleção Postman oficial do SGP (277 requisições, recebida em 2026-12-09). A pasta "Central Assinante [NOVA]" repete os mesmos endpoints da "Central Assinante". A coleção não contém tokens nem credenciais.

## 1. APIs e autenticação

| Família | Prefixo | Autenticação | Escopo | Uso no BFF |
|---|---|---|---|---|
| Central do Assinante | `/api/central/*` | `token`+`app` **ou** `cpfcnpj`+`senha` (senha da central) | Um cliente | Sim — com `token`+`app` |
| Central App | `/api/centralapp/*` | `token` + `login` (+ `password` se "Exigir senha" estiver ligado) ou Basic | Um cliente | Sim |
| URA / CRM / RADIUS / FTTH / Gerenciador CPE | `/api/ura/*`, `/api/crm/*`, `/ws/radius/*`, `/api/fttx/*`, `/api/cpemanager/*` | `token`+`app` ou Basic (usuário do SGP) | **Base inteira** | Apenas o necessário (contatos para OTP, manutenção, Wi-Fi) |

**Consequências:**
- O `token`+`app` dá acesso a **todos** os clientes. Ele fica **só no BFF**, cifrado (ADR-0002), e nunca vai para o app. A autorização por cliente (o documento do token Abby precisa ser dono do contrato) é responsabilidade do BFF — o SGP não faz isso por nós quando usamos `token`+`app`.
- Login por OTP (RN-01) exige configurar o Central App no SGP com **modo CPF/CNPJ** e **"Exigir senha" desligado**. Assim não dependemos da senha da central. **Validar se isso afeta a central web do SGP (P-13).**
- `URA › Cliente – Consultar` devolve `contratoCentralSenha` (senha da central **em texto puro**). O adaptador deve descartar esse campo na desserialização, e respostas brutas do SGP **nunca** vão para log.

## 2. Mapeamento RF → endpoint

| RF | Função | Endpoint SGP | Situação |
|---|---|---|---|
| RF-001/002 | Localizar cliente e contatos para OTP | `URA › Cliente – Consultar` (`cpfcnpj`, `tipo_contato=whatsapp,celular,email`) | ✅ |
| RF-002 | OTP por WhatsApp e e-mail | AbbyChat (rota interna) e SMTP — **não** usa o SGP. O `URA › SMS - Enviar` foi descartado: os gateways de SMS do SGP da Vip's são `HTTP Genérico`, sem SMS real | ✅ ver ADR-0007 |
| RF-004 | Contratos do documento + situação | `Central › Contrato - Listar` / `CRM › Consulta Contratos por CPFCNPJ` | ✅ |
| RF-005/006 | Situação ativo/suspenso/cancelado | `contratoStatus` em Cliente – Consultar | ✅ mapear códigos no spike |
| RF-010/011 | Faturas abertas e pagas (6 meses) | `Central › Fatura – Listar` (`status`, `offset`, `limit`) ou `URA › Fatura – Listar` (filtro `data_pagamento_inicio`) | ✅ |
| RF-012 | PDF do boleto | `link` da fatura / `Fatura – Segunda via` (`link_pdf`) | ✅ |
| RF-013 | Linha digitável | campo `linhadigitavel` | ✅ |
| RF-014 | Pix | `Central › Fatura – Gerar PIX /{id_titulo}` | ✅ |
| RF-015 | Confirmação do pagamento | **Não há webhook** na coleção → polling de `Fatura – Listar` para faturas "em pagamento" | ⚠️ polling (já previsto no 04 §6) |
| RF-016 | Cartão avulso | `Fatura - Pagar via Cartão Checkout` (página do gateway) **ou** `Pagar via Cartão de Crédito` (**exige número e CVV**) | ⚠️ ver §3 |
| RF-017/018 | Cartão salvo e recorrência | `Gateway Cartão - Listar`, `Cartão de Crédito - Cadastrar` (**exige número e CVV**; `payment_token` opcional), `Cobrança Recorrente - Cadastrar/Delete`, `Cartão - Delete` | ⚠️ ver §3 |
| RF-020 | Notas fiscais (PDF) | `Nota Fiscal – Listar` (token+app+contrato): a Vip's emite **nota modelo 21**, com `link` para um PDF público no domínio do SGP (`/spublic/notafiscal/<uuid>`, sem token). `NFCom - Listar` volta **vazio** (não há NFCom); portanto **não há XML** | ⚠️ só PDF (decisão de 2026-12-09) |
| RF-021 | Contrato e termos | **`URA › Contrato – Imprimir`** `GET /api/contratos/print/{tipo}` com token+app e `contrato` **no corpo do formulário** (na query o SGP responde 404). `contrato` e `termocomodato` voltam PDF; `termoadesao` voltava **HTML** no spike e passou a voltar **PDF** (conferido em 2026-12-15; o catálogo agora diz `pdf`) (o BFF converte em texto); `contratofidelidade` e `termoprivacidade` não estão cadastrados na Vip's. `Centralapp › Contrato - PDF` exige a senha do cliente e não serve | ✅ contrato, adesão e comodato; o termo de cancelamento **não é exposto** |
| RF-022/023 | Assinatura eletrônica | `Assinaturas - Listar/Detalhe` (e `Contrato - PDF`) são do `centralapp` e **exigem login e senha do serviço do cliente**: com token+app dão 403. O app só tem OTP e não guarda senha de cliente | ⚠️ **v1 pela Central** (2026-12-15): o app abre `centralweb/assinaturas` no navegador; sem status no app. Integração plena segue adiada até existir variante com token+app (perguntar à TSMX/Abby). `Termo de Aceite` (`/api/contrato/termoaceite/{contrato}`, token+app) existe, mas é um aceite simples e curto, não o termo de adesão em PDF |
| RF-030 | Status da conexão | `Central › Serviço Internet – Verificar disponibilidade` (`status`, `msg`: "Serviço Online/Offline") | ✅ |
| RF-032 | Teste na CPE | Não usado — via Abby ACS (ADR-0006) | — |
| RF-040–044 | Wi-Fi e dispositivos | Não usado — via Abby ACS (ADR-0006). O SGP tem `CPE Manage` e `Gerenciador CPE`, mas a Vips gerencia as CPEs pelo GenieACS | — |
| RF-063 / RF-081 | Manutenção e massiva | `URA › Manutenção - Listar/Cadastrar/Alterar/Deletar` com escopo por **POP, NAS, AP, fonte, switch, OLT, PON e CTO**; o cliente lê em `Centralapp › Avisos - Listar` | ✅ resolve P-08 |
| — | Chamados | `Central › Chamado – Criar/Listar` | Fica no AbbyChat (RN-53) |

## 3. Cartão de crédito — conclusão (risco R-09 confirmado)

- **Pagar uma fatura:** existe `Pagar via Cartão Checkout`, que usa a página do próprio gateway. O número do cartão não passa pela Abby → **SAQ A**. ✅ Esse é o caminho da v1.
- **Salvar cartão e ativar recorrência:** `Cartão de Crédito - Cadastrar` recebe `numero` e `cvv`. Se o BFF repassar esses dados, o BFF e o servidor (o mesmo do AbbyChat) entram no **escopo PCI DSS completo** (SAQ D). **Não é viável para a Abby agora.**
- Saída possível: o campo `payment_token` ("caso a gateway exija") e o `gateway_token` devolvido por `Gateway Cartão - Listar`. Gateways como a Efí tokenizam o cartão **no aparelho** com o SDK deles e geram um `payment_token`. O gateway da Vips é a **Efí**, que gera o `payment_token` no aparelho (biblioteca `payment-token-efi`, com opção de token reutilizável para recorrência). Falta confirmar que o SGP aceita o cadastro **só com `payment_token`**.
- **Decisão proposta:** v1 = cartão avulso por Checkout. Recorrência pelo app **somente** se o teste com `payment_token` passar sem enviar número e CVV. Senão, a recorrência é cadastrada pela página do gateway/SGP, aberta no navegador do app. (P-16)

## 4. Itens para o spike (Sprint 0)

1. Formato de resposta de `Fatura – Gerar PIX` (copia-e-cola, QR em imagem ou só texto).
2. Códigos de `contratoStatus` e `statusid` (ativo, suspenso, reduzido, cancelado). **Parcial (2026-12-09):** observados `contratoStatus=1` / `"Ativo"` (contratos) e, nas faturas, `statusid=1` / `"Gerado"` (aberta) e `statusid=2` / `"Pago"`. Suspenso, reduzido, cancelado e fatura cancelada seguem como hipótese; confirmar com contratos/faturas nesses estados.
3. Teste de `Cartão - Cadastrar` só com `payment_token`, com o gateway da Vips.
4. Como as faturas pagas por Pix aparecem no `Fatura – Listar` e com que atraso (define o intervalo do polling).
5. API do Abby ACS para o BFF (Wi-Fi, hosts, TR-143 na XC220-G3, reboot).
6. Segmentação do push de massiva: a manutenção é por POP/OLT/PON/CTO, mas o push é por contrato. É preciso mapear contrato → ONU → PON/CTO (`FTTH › Listar ONUs vinculadas a CTO`, `Listar ONU por OLT`) e guardar em cache no BFF, atualizado diariamente.
7. Limites de requisição (*rate limit*) da API do SGP; a coleção não informa.

**Formato real confirmado (2026-12-09):**
- `URA › Cliente – Consultar`: `telefones` e `emails` são listas de objetos `{id, tipoContato, contato, inscricoes}`; o valor está em `contato`.
- `Central › Fatura – Listar` devolve `{paginacao: {offset, limit, parcial, total}, faturas: [...]}`; as chaves lidas pelo adaptador (`id`, `statusid`, `valor`, `valorcorrigido`, `vencimento`, `data_pagamento`, `linhadigitavel`, `link`) existem.
- Itens 1, 3, 4 e 7 ficam abertos: exigem ações com efeito no SGP de produção (Pix, cartão, pagamento, carga) e dependem de decisão do Wellington.

## 5. Funções extras que a API oferece (fora do escopo atual)

| Função | Endpoint | Observação |
|---|---|---|
| Declaração anual de quitação de débitos | `Centralapp › Declaração de Quitação - Baixar` | A Lei 12.007/2009 obriga o fornecedor a emitir essa declaração todo ano. Custo baixo — sugiro incluir como **C** (Could). |
| Extrato de consumo de tráfego | `Central › Extrato de Tráfego` | Útil contra reclamações de lentidão. |
| Liberação em confiança | `Central › Liberação por Confiança` | Fora de escopo por decisão (resposta 11). |

**Documentos, formato real confirmado (2026-12-10, só leitura, dados mascarados):**
- `Nota Fiscal – Listar` devolve uma **lista** de objetos com `numero` (int), `serie` (texto), `modelo` (`"21"`), `status` (int; só se viu `2`), `valortotal` (float), `data_emissao` (`AAAA-MM-DD HH:MM:SS`), `link` e **`data_cancela`, que vem como o TEXTO `"None"` quando a nota não foi cancelada** (a checagem é por texto, não por vazio). Não há campo `id`: o BFF identifica a nota por `<serie>-<numero>`.
- O `link` abre o PDF sem credencial. O BFF só o busca se for do mesmo host/esquema do SGP e do caminho `/spublic/notafiscal/`, sem seguir redirecionamentos, com teto de 10 MB e conferindo `%PDF`. O httpx registra URLs em log: `configurar_logs` o silencia (há teste).
- `URA › Contrato – Imprimir` é `GET` com corpo de formulário. Modelo não cadastrado volta HTML de ~128 bytes com `window.print()`.
- Em aberto: o significado dos códigos de `status` da nota (por ora só se oculta a com `data_cancela` preenchida).
