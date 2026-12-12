export type Amostra = { t: number; bytes: number }; // t em ms desde o início; bytes acumulados

export function mbps(bytes: number, ms: number): number {
  return ms <= 0 ? 0 : (bytes * 8) / (ms / 1000) / 1_000_000;
}

export function mediana(v: number[]): number {
  if (v.length === 0) return 0;
  const o = [...v].sort((a, b) => a - b);
  const m = Math.floor(o.length / 2);
  return o.length % 2 ? o[m] : (o[m - 1] + o[m]) / 2;
}

export function jitter(v: number[]): number {
  if (v.length < 2) return 0;
  let soma = 0;
  for (let i = 1; i < v.length; i++) soma += Math.abs(v[i] - v[i - 1]);
  return soma / (v.length - 1);
}

/** Velocidade entre a 1ª amostra depois de `descartarMs` (fim da aceleração do TCP) e a última. */
export function velocidadeNaJanela(amostras: Amostra[], descartarMs: number): number {
  const ini = amostras.find((a) => a.t >= descartarMs);
  const fim = amostras[amostras.length - 1];
  if (!ini || !fim || fim.t <= ini.t) return 0;
  return mbps(fim.bytes - ini.bytes, fim.t - ini.t);
}
