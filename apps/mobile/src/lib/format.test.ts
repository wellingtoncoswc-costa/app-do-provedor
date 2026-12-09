import { documentoCompleto, formatarData, formatarMoeda, mascararDocumento, mesReferencia } from './format';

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
