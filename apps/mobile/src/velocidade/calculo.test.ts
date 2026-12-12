import { jitter, mbps, mediana, velocidadeNaJanela } from './calculo';

describe('calculo', () => {
  it('mbps converte bytes e milissegundos', () => {
    expect(mbps(125_000_000, 1000)).toBeCloseTo(1000, 5); // 125 MB em 1 s = 1 Gb/s
    expect(mbps(1_000_000, 0)).toBe(0);
  });

  it('mediana de quantidade par e ímpar; vazia = 0', () => {
    expect(mediana([10, 30, 20])).toBe(20);
    expect(mediana([10, 20, 30, 40])).toBe(25);
    expect(mediana([])).toBe(0);
  });

  it('jitter é a média das diferenças entre amostras seguidas', () => {
    expect(jitter([10, 12, 9, 9])).toBeCloseTo((2 + 3 + 0) / 3, 5);
    expect(jitter([10])).toBe(0);
  });

  it('velocidadeNaJanela descarta o começo e mede o restante', () => {
    const amostras = [
      { t: 0, bytes: 0 },
      { t: 500, bytes: 10_000_000 }, // aceleração, descartada
      { t: 1000, bytes: 20_000_000 },
      { t: 6000, bytes: 20_000_000 + 625_000_000 },
    ];
    // de t=1000 a t=6000: 625 MB em 5 s = 1000 Mb/s
    expect(velocidadeNaJanela(amostras, 1000)).toBeCloseTo(1000, 3);
  });

  it('velocidadeNaJanela sem amostras suficientes devolve 0', () => {
    expect(velocidadeNaJanela([], 1000)).toBe(0);
    expect(velocidadeNaJanela([{ t: 0, bytes: 0 }, { t: 500, bytes: 1 }], 1000)).toBe(0);
  });
});
