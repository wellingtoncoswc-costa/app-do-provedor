import { bloqueioDoContrato, deveEnviarAoHistorico, redeMovel } from './regras';

describe('regras do teste de velocidade', () => {
  it('RN-34: dados móveis não representam a fibra e não vão ao histórico', () => {
    expect(redeMovel('CELLULAR')).toBe(true);
    expect(redeMovel('WIFI')).toBe(false);
    expect(deveEnviarAoHistorico('CELLULAR')).toBe(false);
    expect(deveEnviarAoHistorico('WIFI')).toBe(true);
    expect(deveEnviarAoHistorico('ETHERNET')).toBe(true);
    // rede ainda não identificada (ou desconhecida) não prova que é a fibra: não entra no histórico
    expect(deveEnviarAoHistorico(undefined)).toBe(false);
    expect(deveEnviarAoHistorico('UNKNOWN')).toBe(false);
    expect(deveEnviarAoHistorico('NONE')).toBe(false);
  });

  it('P-07: contrato suspenso bloqueia o teste', () => {
    expect(bloqueioDoContrato('suspenso')).toMatch(/suspens/i);
    expect(bloqueioDoContrato('ativo')).toBeNull();
    expect(bloqueioDoContrato(undefined)).toBeNull();
  });
});
