# ADR-0011 — Mídia no chat do app: upload e download pelo BFF

- **Status**: Aceito
- **Data**: 2026-12-09

## Contexto
RF-051/RN-51: imagem, PDF e áudio no chat (ADR-0009). Arquivos de assinantes são entrada não confiável, e a mídia do AbbyChat é servida por uma pasta pública protegida só pelo nome (telecomia ADR 0012).

## Decisão
1. **Upload** `POST /v1/chat/anexos` (multipart, sessão obrigatória, 202): o **tipo vem dos bytes** (assinaturas no offset 0; JPEG, PNG, WebP, PDF, m4a, ogg), nunca do MIME nem do nome enviados; 10 MB (áudio 5 MB); 10 envios por minuto por documento; o documento vem da sessão. O AbbyChat valida de novo (cota diária de 30).
2. **Download** `GET /v1/chat/anexos/{mensagem}/{indice}` em *stream*, sempre com o documento da sessão. O BFF **só repassa** `Content-Type` da lista fechada, recusa tipo fora dela e arquivo acima de 20 MB, responde com `nosniff` e `Cache-Control: private`, e **fecha o upstream** ao terminar. Não existe, para o app, URL pública da mídia.
3. Erros sem nome de arquivo, legenda nem CPF: 415 `TIPO_NAO_SUPORTADO`, 413 `ARQUIVO_GRANDE`, 429 `COTA_DIARIA`/`LIMITE_DE_MENSAGENS`, 404 `ANEXO_NAO_ENCONTRADO` (uniforme: dono errado = inexistente), 502 `CHAT_INDISPONIVEL`.
4. **Nginx:** corpo grande (`11m`) **só** em `location = /v1/chat/anexos`; nas demais rotas o limite segue em 64k.
5. O histórico passa a trazer `anexos` com `{indice, tipo, nome, mime, tamanho_bytes, disponivel}`; o adaptador filtra os campos (nunca URL nem código de Pix).

## Consequências
- (+) Conteúdo hostil é recusado por bytes em duas camadas; o app só enxerga mídia de quem é dono.
- (−) O BFF lê o arquivo na memória (até 10 MB) para validar os bytes; com muitos uploads simultâneos isso pesa (o limite por minuto e o Nginx contêm o abuso).
- (−) Sem antivírus e sem reencodar imagens: risco residual, igual ao da mídia do WhatsApp.
- (−) O FastAPI lê o corpo multipart antes de a rota rodar; quem corta o corpo grande é o **Nginx** (`11m`), então o BFF não deve ficar exposto sem ele.
