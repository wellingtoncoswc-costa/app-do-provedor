# T3: aparelhos (RN-06, RF-008) e endurecimento do login — Plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Limitar a 5 aparelhos por documento, deixar o assinante listar e revogar aparelhos, e fechar a enumeração de CPF no login.

**Architecture:** Registro de aparelhos por documento no `KeyValueStore` (lista JSON). O JWT ganha `fam` e a dependência `sessao` (agora assíncrona) recusa famílias revogadas. `iniciar` devolve contatos falsos e estáveis (HMAC do documento) para CPF sem cadastro; um limitador por IP protege `iniciar` e `enviar-codigo`.

**Branch:** `feat/t3-aparelhos-e-login` (empilhada sobre `feat/t2-otp-whatsapp-email`). Comandos em `services/bff`. Fora do escopo: tela do app (sem design aprovado) e captcha.

---

### Task 1: Registro de aparelhos e RN-06 (`app/services/auth.py`)
- [ ] Testes (`tests/test_aparelhos.py`): `test_RN06_sexto_login_revoga_o_mais_antigo`, `test_RN06_mesmo_aparelho_nao_ocupa_nova_vaga`, `test_RN06_renovar_atualiza_ultimo_uso`, `test_RN06_refresh_do_revogado_falha`.
- [ ] Implementar: chave `aparelhos:<doc>` (lista `{fam, dev, nome, criado_em, ultimo_uso}`); `verificar(..., nome)` registra; `renovar` atualiza; revogar = `familia-revogada:<fam>`. Comentário `ponytail:` sobre a falta de atomicidade.

### Task 2: Revogação imediata do access token
- [ ] Testes: `test_RF008_access_de_aparelho_revogado_e_recusado_na_hora`.
- [ ] JWT com `fam`; `AuthService.familia_ativa`; `sessao` assíncrona que consulta; `Sessao.familia`.

### Task 3: Endpoints RF-008
- [ ] Testes (`tests/test_api_aparelhos.py`): listar marca `atual`; revogar outro aparelho; revogar o atual encerra a sessão; não revoga aparelho de outro documento; `nome_dispositivo` opcional e limitado.
- [ ] `GET /v1/conta/aparelhos`, `DELETE /v1/conta/aparelhos/{id}`; `VerificarEntrada.nome_dispositivo`.

### Task 4: Resposta neutra (RN-02)
- [ ] Testes (`tests/test_enumeracao.py`): `test_RN02_cpf_sem_cadastro_devolve_contatos_estaveis`, `test_RN02_forma_da_resposta_igual`, `test_RN02_fantasma_nao_envia_codigo`, `test_RN02_fantasma_verificar_sempre_invalido_e_bloqueia_apos_5`.
- [ ] `iniciar` gera contatos falsos por HMAC do documento; desafio com `fantasma: true`; `enviar_codigo` e `verificar` tratam o fantasma sem enviar/validar.

### Task 5: Limite por IP
- [ ] Testes: `test_iniciar_limita_por_ip` (429 `LIMITE_DE_TENTATIVAS` + `Retry-After`), `test_enviar_codigo_limita_por_ip`, `test_ip_vem_do_header_configurado`.
- [ ] `Settings.ip_header`; função de IP + limitador no store; aplicado nas duas rotas.

### Task 6: Docs, verificação e PR
- [ ] ADR-0008, RN-06 esclarecida, `docs/05`, `docs/07`, `docs/pendencias.md` (tela de aparelhos sem design).
- [ ] `pytest`, `ruff check`, `ruff format --check`, `mypy app`; revisão do diff (segredos, logs, autorização por documento); PR empilhado sobre o #5.

**Pronto quando:** testes verdes; RN-06 e RF-008 cobertos; CPF inexistente indistinguível pela forma da resposta; nenhum dado pessoal em log.
