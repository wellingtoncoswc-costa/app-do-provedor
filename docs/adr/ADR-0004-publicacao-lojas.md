# ADR-0004 — Publicação nas lojas: um build por tenant, na conta do tenant

- **Status**: Proposto (depende de P-02)
- **Data**: 2026-12-09

## Contexto
O produto é white-label da Abby. A diretriz 4.2.6 da App Store rejeita apps criados a partir de template comercial ou serviço de geração de apps, a menos que o envio seja feito pelo próprio dono do conteúdo. Fornecedores de apps white-label relatam rejeições quando o envio sai da conta do fornecedor. O Google Play é menos restritivo, mas exige conta de organização verificada.

Opções:
1. **Um app por tenant, publicado na conta do tenant** (Abby como membro/admin).
2. Um app único "Abby" em que o usuário escolhe o provedor, publicado na conta da Abby.
3. Um app por tenant na conta da Abby — **alto risco de rejeição**.

## Decisão (proposta)
Opção 1. Cada provedor abre as contas Apple Developer (organização, com D-U-N-S) e Google Play Console; a Abby é convidada como Admin/App Manager e opera os builds com EAS Submit.

## Consequências
- (+) Conforme a 4.2.6; app com a marca do provedor, que é o que o provedor quer vender ao cliente.
- (−) Cada tenant paga a anuidade da Apple (US$ 99) e a taxa única do Google (US$ 25), e precisa do D-U-N-S (prazo de dias a semanas).
- (−) Onboarding de tenant fica mais lento. Mitigação: checklist de onboarding.
- A opção 2 continua como alternativa para provedores pequenos que não queiram conta própria (requer tela de seleção de provedor e marca neutra).
