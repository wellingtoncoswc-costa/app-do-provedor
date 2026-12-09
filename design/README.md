# Design — MVP aprovado

Telas do app **Vip's Fibra Cliente** aprovadas em 2026-12-09.

- **Canvas interativo (fonte viva):** https://claude.ai/artifact/EWDiawLAgFzuxkSvr4iTKL — use *Play* para navegar.
- **`telas/`**: cópia versionada de cada tela (formato `.dc.html` do canvas). Os arquivos precisam do runtime do canvas para renderizar; aqui servem como referência de layout, textos e estados.
- **`assets/`**: logo azul, logo branca e símbolo, recortados dos arquivos enviados pela Vip's Fibra.
- **`tokens.json`**: cores, fontes, raios e espaçamentos. O tema do app (`apps/mobile/src/theme`) é gerado a partir dele.

| # | Tela | Arquivo | Requisitos |
|---|---|---|---|
| 01 | Login | `Main.dc.html` | RF-001 |
| 02 | Código de verificação | `Codigo.dc.html` | RF-002 |
| 03 | Escolher contrato + biometria | `Contratos.dc.html` | RF-003, RF-004 |
| 04 | Início | `Home.dc.html` | RF-010, RF-030 |
| 05 | Faturas | `Faturas.dc.html` | RF-010 a RF-013 |
| 06 | Pagar com Pix | `Pix.dc.html` | RF-014, RF-015 |
| 07 | Pagar com cartão | `Cartao.dc.html` | RF-016 |
| 08 | Cartões e pagamento automático | `Cartoes.dc.html` | RF-017, RF-018 |
| 09 | Documentos | `Documentos.dc.html` | RF-020 a RF-023 |
| 10 | Teste de velocidade | `Speedtest.dc.html` | RF-031 a RF-034 |
| 11 | Meu Wi-Fi | `Wifi.dc.html` | RF-040 a RF-043 |
| 12 | Dispositivos conectados | `Dispositivos.dc.html` | RF-044 |
| 13 | Atendimento (chat + agente) | `Chat.dc.html` | RF-047, RF-048, RF-050 |
| 14 | Notificações e avisos | `Avisos.dc.html` | RF-063, RF-064 |
| 15 | Minha conta | `Perfil.dc.html` | RF-007 a RF-009 |
| 16 | Início — contrato suspenso | `Suspenso.dc.html` | RF-006, RN-03 |

Os dados nas telas (nomes, valores, contratos) são exemplos.
