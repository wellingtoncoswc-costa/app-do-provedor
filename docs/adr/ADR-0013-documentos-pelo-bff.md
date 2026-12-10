# ADR-0013 — Documentos do assinante: sempre pelo BFF, sem URL no app

- **Status**: Aceito
- **Data**: 2026-12-10

## Contexto
RF-020/021: notas fiscais e documentos do contrato. O SGP entrega a nota como um `link` público e secreto (`/spublic/notafiscal/<uuid>`, sem credencial), o contrato por `GET` com corpo de formulário e o termo de adesão como **HTML com script**. A API de assinaturas exige a senha do cliente, que o app não tem (OTP).

## Decisão
1. **O app nunca recebe nem informa URL.** Pede por `contrato` (conferido contra a sessão, RN-09) e por um identificador opaco `<serie>-<numero>`; o BFF **lista de novo no SGP**, acha a nota e baixa. Identificador malformado, nota inexistente ou tipo fora da lista é 404 sem tocar no ERP (quando já é inválido na origem).
2. **Anti-SSRF no link da nota:** mesmo host e esquema do SGP, caminho `/spublic/notafiscal/`, sem `@`, `..`, `%` nem `\`, **sem seguir redirecionamentos**, teto de 10 MB lido em *stream* e conteúdo que comece por `%PDF`.
3. **Lista fechada** de documentos do contrato (`contrato`, `termoadesao`, `termocomodato`). Cancelamento, fidelidade, privacidade e aceite web nunca são expostos.
4. **HTML nunca chega ao app:** o termo vira **texto puro** (`html.parser` da biblioteca padrão; descarta `script`, `style`, `head`, `title` e atributos) e sai como `text/plain; charset=utf-8`.
5. Respostas com `nosniff`, `Cache-Control: private, no-store` e nome de arquivo gerado por nós. Limite de 20 consultas por minuto por assinante. **Nada de número, valor, URL ou conteúdo em log** (o httpx é silenciado: ele registra a URL completa).
6. **Só PDF** nas notas (modelo 21 não tem XML) e **assinatura eletrônica adiada**.

## Consequências
- (+) Quem obtiver um token de acesso só enxerga documentos dos contratos do próprio assinante; o link público do SGP não sai do BFF.
- (−) Cada download lista as notas de novo no SGP (uma chamada a mais), sem cache: simples e sempre atual.
- (−) A conversão em texto perde a diagramação do termo (o texto integral foi conferido contra o HTML real).
- (−) O app mostra o termo de adesão como texto, não como o documento assinado.
- Em aberto: o significado dos códigos de `status` da nota; período de 12 meses (RN-20).
