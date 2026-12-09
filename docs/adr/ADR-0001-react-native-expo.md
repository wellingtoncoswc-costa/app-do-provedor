# ADR-0001 — React Native com Expo para o app mobile

- **Status**: Aceito
- **Data**: 2026-12-09

## Contexto
O app precisa rodar em Android e iOS com uma única base de código e ser white-label. A stack de frontend da Abby já é React/TypeScript (AbbyChat).

## Decisão
React Native com **Expo** (workflow com prebuild/development builds), TypeScript strict, Expo Router.

## Consequências
- (+) Reaproveita o conhecimento de React/TS, as libs e o cliente de API compartilhado.
- (+) EAS Build/Submit/Update simplificam builds por tenant e correções OTA.
- (+) Módulos nativos (biometria, SecureStore, push, câmera) já prontos.
- (−) Teste de velocidade no celular de alto desempenho pode exigir módulo nativo (medir throughput no JS limita em links acima de ~500 Mbps). Mitigação: módulo nativo próprio, se necessário.
- Alternativa considerada: Flutter (performance), descartada por falta de alinhamento com a stack da Abby.
