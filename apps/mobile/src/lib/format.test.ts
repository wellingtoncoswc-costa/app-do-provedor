import {
  documentoCompleto,
  formatarData,
  formatarMoeda,
  formatarUltimoUso,
  mascararDocumento,
  mesReferencia,
} from './format';

describe('formatação', () => {
  it('mascara CPF enquanto digita', () => {
    expect(mascararDocumento('529')).toBe('529');
    expect(mascararDocumento('5299822')).toBe('529.982.2');
    expect(mascararDocumento('52998224725')).toBe('529.982.247-25');
  });

  it('mascara CNPJ', () => {
    expect(mascararDocumento('11222333000181')).toBe('11.222.333/0001-81');
  });

  it('reconhece documento completo', () => {
    expect(documentoCompleto('529.982.247-25')).toBe(true);
    expect(documentoCompleto('529.982')).toBe(false);
  });

  it('formata moeda e datas', () => {
    expect(formatarMoeda(99.9).replace(/\s/g, ' ')).toBe('R$ 99,90');
    expect(formatarData('2027-01-10')).toBe('10/01/2027');
    expect(formatarData('2027-01-10', false)).toBe('10/01');
    expect(mesReferencia('2027-01-10')).toBe('Janeiro de 2027');
  });
});

describe('último uso do aparelho', () => {
  const agora = 1_800_000_000; // segundos
  it('usa texto relativo', () => {
    expect(formatarUltimoUso(agora - 20, agora)).toBe('Agora');
    expect(formatarUltimoUso(agora - 5 * 60, agora)).toBe('Há 5 min');
    expect(formatarUltimoUso(agora - 3 * 3600, agora)).toBe('Há 3 h');
    expect(formatarUltimoUso(agora - 30 * 3600, agora)).toBe('Ontem');
    expect(formatarUltimoUso(agora - 4 * 86400, agora)).toBe('Há 4 dias');
  });

  it('passando de uma semana mostra a data', () => {
    expect(formatarUltimoUso(agora - 20 * 86400, agora)).toMatch(/^\d{2}\/\d{2}\/\d{4}$/);
  });

  it('relógio do aparelho adiantado não gera tempo negativo', () => {
    expect(formatarUltimoUso(agora + 600, agora)).toBe('Agora');
  });
});
