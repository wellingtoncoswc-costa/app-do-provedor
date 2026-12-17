# 07 — Matriz de Rastreabilidade

Mantida a cada PR. A coluna "Testes" é preenchida durante o desenvolvimento.

| RF | RN | UC | Objetivo | Testes |
|---|---|---|---|---|
| RF-001, RF-002 | RN-01, RN-02 | UC-01 | OB-04 | `test_enumeracao.py`, `test_limite_ip.py`, `test_sgp_client.py` (contatos no formato real), `test_abbychat_sender.py`, `test_smtp_sender.py`, `test_otp_wiring.py` |
| RF-003 | RN-04 | UC-01 | OB-04 | `store.test.ts` (ativar, verificar, invalidada, desativar, exclusão de dados); app: `index.tsx`, `contratos.tsx`, `conta.tsx` |
| RF-004 | RN-05 | UC-02 | — | — |
| RF-005, RF-006 | RN-03 | UC-01 | — | `test_RF005_situacao_do_contrato` |
| RF-008, RF-009 | RN-06, RN-31 | — | LGPD | RF-008/RN-06: `test_aparelhos.py`, `test_api_aparelhos.py`; app: `aparelhos.tsx`, `format.test.ts` RF-009/RN-31: `test_excluir_dados.py` (BFF), `exclusao.test.ts` e `store.test.ts` (app) |
| RF-010, RF-011 | RN-10, RN-11 | UC-03 | OB-02 | — |
| RF-012, RF-013 | — | UC-05 | OB-01 | — |
| RF-014, RF-015 | RN-12, RN-13 | UC-03 | OB-02 | — |
| RF-016 a RF-018 | RN-14 a RN-17 | UC-04 | OB-02, OB-03 | — |
| RF-020, RF-021 | RN-20, RN-21 | UC-05 | OB-01 | `test_documentos_api`, `test_sgp_documentos`, `test_documentos_dominio` (RF-020 só PDF; ver ADR-0013) |
| RF-022, RF-023 | RN-22, RN-23 | UC-06 | — | **parcial** (v1: abre a Central do SGP; a API de assinaturas exige a senha do cliente) |
| RF-030 | RN-30 | — | OB-01 | — |
| RF-031 a RF-034 | RN-32 a RN-35 | UC-07 | OB-01 | T8 (celular): RF-031, RF-033 (Wi-Fi × dados móveis e faixa 2,4/5 GHz no Android pela aba Wi-Fi: `analise.test.ts`, `lerSinal.test.ts`) e RF-034 (assinante): `calculo.test.ts`, `medir.test.ts`, `regras.test.ts` (app); `test_velocidade.py`, `test_api_velocidade.py` (BFF). RF-032 (CPE) e a visão do atendente: pendentes |
| RF-040 a RF-044, RF-046 | RN-40 a RN-45, RN-47, RN-48 | UC-08 | OB-01 | — |
| RF-045 | RN-46 | UC-09 | OB-01 | — |
| RF-050 a RF-054 | RN-50 a RN-53 | UC-10 | OB-01 | — |
| RF-060 a RF-065 | RN-60 a RN-63 | UC-11 | OB-02 | — |
| RF-070 a RF-072 | RN-70 a RN-72 | — | OB-05 | — |
| RF-047, RF-048 | RN-49 | UC-12 | OB-01 | — |
| RF-080 a RF-087 | RN-80 a RN-84, RN-62 | UC-11, UC-13 | OB-01 | T12 (recorte 1, ADR-0005 emendado): RF-080, RF-083 (aparelhos), RF-084, RF-087 em `test_admin_api` e nos testes do AbbyChat; RF-081, 082, 085, 086 dependem de T11/T7/T8 |
| RF-050, RF-052, RF-053 | RN-50, RN-52 | — | — | `test_chat_api.py`, `test_chat_adaptadores.py` (BFF); AbbyChat: `test_app_chat.py`. Tela do app: T6a parte C. RF-051 (mídia) e RF-054 (push): T6b/T6c |
| RF-054, RF-060, RF-061, RF-064, RF-065 | RN-60, RN-61, RN-63 | — | OB-01 | T11: `test_notificacoes.py`, `test_api_notificacoes.py`, `test_push_expo.py`, `test_job_lembretes.py`, `test_chat_api.py` (push do chat); app: `destino.test.ts` e `store.test.ts`, telas `notificacoes.tsx` e `preferencias-notificacoes.tsx`, registro do token em `usePush.ts`. RF-062/063: fora do recorte |
| RF-051 | RN-51 | — | — | `test_chat_midia_dominio.py`, `test_chat_midia_adaptador.py`, `test_chat_anexos_api.py` (BFF); AbbyChat: `test_app_chat_midia.py`. Tela do app: T6b parte C |
