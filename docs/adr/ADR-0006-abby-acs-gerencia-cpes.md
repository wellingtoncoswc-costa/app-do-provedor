# ADR-0006 — Abby ACS como único gerenciador das CPEs

- **Status**: Aceito
- **Data**: 2026-12-09

## Contexto
A API do SGP tem um gerenciador de CPE próprio (`/api/cpemanager/*`, `URA › CPE Manage`), mas as CPEs da Vips são gerenciadas pelo GenieACS por meio do **Abby ACS**.

## Decisão
O `CpePort` do BFF usa **somente o Abby ACS**. Os endpoints de CPE do SGP não são usados pelo app, pelo agente de IA nem pelo painel.

## Consequências
- (+) Um único dono por equipamento: sem configurações conflitantes, e a auditoria fica num lugar só (RN-47).
- (+) Fortalece o Abby ACS como componente da suíte, e independe do ERP do tenant.
- (−) Funções de Wi-Fi, dispositivos e teste na CPE só existem para CPEs no GenieACS (~50% hoje). As demais seguem o fluxo de solicitação via AbbyChat (RN-46).
- (−) O Abby ACS precisa expor uma API estável para o BFF: ler e setar Wi-Fi, hosts, TR-143, reboot e status de tarefa (verificar no spike o que já existe).
- Tenants futuros sem GenieACS precisarão de outro adaptador do `CpePort`.
