import type { TesteVelocidade } from '../api/tipos';
import { analisar, canal, medicoesDoComodo, porComodo } from './analise';

describe('analisar', () => {
  it.each([
    [-45, 'excelente'],
    [-50, 'excelente'],
    [-55, 'bom'],
    [-60, 'bom'],
    [-65, 'fraco'],
    [-70, 'fraco'],
    [-71, 'ruim'],
    [-90, 'ruim'],
  ])('sinal %i dBm é %s', (dbm, veredito) => {
    expect(analisar(dbm, 5180).veredito).toBe(veredito);
  });

  it('banda pela frequência', () => {
    expect(analisar(-50, 2437).banda).toBe(2.4);
    expect(analisar(-50, 5180).banda).toBe(5);
    expect(analisar(-50, 5955).banda).toBe(5); // 6 GHz entra como 5: o BFF só conhece 2,4 e 5
  });

  it('sinal fraco manda chegar mais perto', () => {
    expect(analisar(-75, 5180).dicas.join(' ')).toMatch(/aproxime/i);
  });

  it('2,4 GHz com sinal bom sugere a rede de 5 GHz', () => {
    expect(analisar(-50, 2437).dicas.join(' ')).toMatch(/5 GHz/);
  });

  it('5 GHz com sinal ruim lembra do alcance menor', () => {
    expect(analisar(-80, 5180).dicas.join(' ')).toMatch(/2,4 GHz/);
  });

  it('sinal excelente em 5 GHz não traz dica de problema', () => {
    expect(analisar(-40, 5180).dicas).toEqual(['O sinal está ótimo neste ponto.']);
  });
});

const t = (id: string, comodo: string | null, down: number): TesteVelocidade => ({
  id, em: 1, download_mbps: down, upload_mbps: 1, latencia_ms: 1, jitter_ms: 1, comodo, sinal_dbm: null, banda_ghz: null,
});

describe('porComodo', () => {
  it('fica com a medição mais recente de cada cômodo (lista vem do mais novo ao mais antigo)', () => {
    const linhas = porComodo([t('a', 'Sala', 300), t('b', 'sala ', 100), t('c', 'Quarto', 50)]);
    expect(linhas.map((l) => [l.comodo, l.teste.id])).toEqual([['Sala', 'a'], ['Quarto', 'c']]);
  });

  it('ignora testes sem cômodo', () => {
    expect(porComodo([t('a', null, 300)])).toEqual([]);
  });

  it('destaca o melhor e o pior só com 2 ou mais cômodos', () => {
    const duas = porComodo([t('a', 'Sala', 300), t('c', 'Quarto', 50)]);
    expect(duas.map((l) => l.destaque)).toEqual(['melhor', 'pior']);
    expect(porComodo([t('a', 'Sala', 300)])[0].destaque).toBeNull();
  });
});

describe('canal', () => {
  it.each([
    [2412, 1],
    [2437, 6],
    [2472, 13],
    [2484, 14],
    [5180, 36],
    [5745, 149],
    [5885, 177],
  ])('%i MHz é o canal %i', (mhz, n) => {
    expect(canal(mhz)).toBe(n);
  });

  it('6 GHz, frequência fora de canal e valores inválidos não têm canal', () => {
    expect(canal(5955)).toBeUndefined();
    expect(canal(2413)).toBeUndefined();
    expect(canal(0)).toBeUndefined();
  });
});

describe('medicoesDoComodo', () => {
  const t = (id: string, comodo: string | null): TesteVelocidade => ({
    id, em: 0, download_mbps: 100, upload_mbps: 50, latencia_ms: 5, jitter_ms: 1, comodo, sinal_dbm: -55, banda_ghz: 5,
  });

  it('filtra pelo cômodo sem diferenciar caixa nem espaços e mantém a ordem', () => {
    const testes = [t('1', 'Sala'), t('2', 'quarto'), t('3', ' sala '), t('4', null)];
    expect(medicoesDoComodo(testes, 'SALA').map((x) => x.id)).toEqual(['1', '3']);
  });

  it('limita a quantidade', () => {
    const testes = Array.from({ length: 8 }, (_, i) => t(String(i), 'Sala'));
    expect(medicoesDoComodo(testes, 'Sala')).toHaveLength(5);
    expect(medicoesDoComodo(testes, 'Sala', 3)).toHaveLength(3);
  });
});
