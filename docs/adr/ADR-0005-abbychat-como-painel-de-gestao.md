# ADR-0005 — AbbyChat como painel de gestão do app e host do agente de IA de Wi-Fi

- **Status**: Aceito
- **Data**: 2026-12-09

## Contexto
O provedor precisa gerenciar o app: avisos de massiva, notificações, consultas de auditoria e métricas. Também foi decidido que um agente de IA fará configurações de Wi-Fi pelo chat. A equipe do provedor já trabalha no AbbyChat, que tem perfis Admin e Supervisor e já roda um agente de IA com ferramentas.

## Decisão
1. **Não haverá painel próprio do app.** A gestão é um módulo "App do Assinante" dentro do AbbyChat, restrito aos perfis Admin e Supervisor.
2. O BFF expõe uma **API administrativa** (`/admin/*`) e uma **API de ferramentas do agente** (`/agent-tools/*`). O AbbyChat consome as duas e nunca acessa o banco do app diretamente.
3. As regras de negócio (validações de Wi-Fi, limites, auditoria) **ficam no BFF**. O AbbyChat e o agente de IA são clientes. Assim, a mesma regra vale para o formulário do app, o agente e o painel.
4. Alterações feitas pelo agente exigem uma confirmação do assinante, gerada pelo BFF e aceita no app (um token de uso único ligado à proposta).

## Consequências
- (+) Uma única ferramenta para a equipe do provedor; aproveita usuários, perfis e auditoria do AbbyChat.
- (+) Reforça o AbbyChat como centro da suíte Abby.
- (−) Acoplamento: o AbbyChat precisa conhecer o app. Mitigação: o módulo consome só a API versionada do BFF.
- (−) Todo tenant do app precisa ser também cliente do AbbyChat. Isso é uma **decisão de produto**: o app vira um complemento do AbbyChat, e não um produto independente.
- (−) Um agente com permissão de escrita na CPE é uma superfície de ataque (injeção de prompt). Mitigações na RN-49 e em 05 §2.

## Emenda (2026-12-10, T12 recorte 1)
- A API administrativa fica em **`/internal/admin/*`** (não `/admin/*`): o Nginx público já devolve 404 para `/internal/`, então a rota só é alcançável pela rede interna. Chave própria (`BFF_ADMIN_KEY`), comparada em tempo constante; sem a chave configurada a rota responde 404.
- O AbbyChat envia usuário e perfil em cabeçalhos e o BFF **revalida a regra de cada ação** (ver: `admin`/`supervisor`; revogar: só `admin`). Isso confia no AbbyChat inteiro: um AbbyChat comprometido poderia forjar a identidade (mesmo nível de confiança dos canais de chat e de OTP). O AbbyChat trata `developer` como `admin`.
- A **auditoria fica no AbbyChat** (Postgres, durável), gravada **antes** da ação e **falhando fechado**; o BFF registra só um evento sem CPF. O documento na auditoria vai mascarado, com um hash para cruzar registros.
- O painel enxerga só nome do aparelho, datas e um identificador opaco (hash da família de sessão, que nunca sai do BFF).
- O recorte 1 cobre RF-080, RF-083 (aparelhos), RF-084 e RF-087. Avisos, notificações, Wi-Fi, velocidade, métricas e flags entram com as tarefas de que dependem.
