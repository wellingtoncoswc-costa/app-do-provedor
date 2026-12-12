import { type Amostra, jitter, mediana, velocidadeNaJanela } from './calculo';

export type Transporte = {
  /** Uma ida e volta ao servidor, em ms. Deve respeitar `sinal` (limite de tempo e cancelamento). */
  ping: (sinal: AbortSignal) => Promise<number>;
  /** Uma conexão de download: baixa em laço, avisando os bytes recebidos, até `sinal` abortar. */
  baixar: (sinal: AbortSignal, aoMover: (bytes: number) => void) => Promise<void>;
  /** Uma conexão de upload: envia em laço, avisando os bytes enviados, até `sinal` abortar. */
  enviar: (sinal: AbortSignal, aoMover: (bytes: number) => void) => Promise<void>;
};

export type Config = {
  amostrasPing: number;
  conexoes: number;
  duracaoMs: number;
  descartarMs: number;
  pingTimeoutMs: number;
  agora: () => number;
  dormir: (ms: number) => Promise<void>;
};

export const CONFIG_PADRAO: Config = {
  amostrasPing: 10,
  conexoes: 4,
  duracaoMs: 10_000, // RN-32
  descartarMs: 1000, // aceleração do TCP
  pingTimeoutMs: 8000,
  agora: () => Date.now(),
  dormir: (ms) => new Promise((r) => setTimeout(r, ms)),
};

export type Etapa = 'latencia' | 'download' | 'upload';
export type Progresso = { etapa: Etapa; fracao: number; mbps?: number };
export type Resultado = { download_mbps: number; upload_mbps: number; latencia_ms: number; jitter_ms: number };

export class TesteCancelado extends Error {}
export class ServidorIndisponivel extends Error {}

const PASSO_PROGRESSO_MS = 200;

export async function medir(
  t: Transporte,
  cfg: Config,
  aoProgredir: (p: Progresso) => void,
  cancelar?: AbortSignal,
): Promise<Resultado> {
  await pingar(t, cfg, cancelar); // aquecimento (DNS, TLS): descartado, senão infla a latência e o jitter
  const pings: number[] = [];
  for (let i = 0; i < cfg.amostrasPing; i++) {
    if (cancelar?.aborted) throw new TesteCancelado();
    pings.push(await pingar(t, cfg, cancelar));
    aoProgredir({ etapa: 'latencia', fracao: (i + 1) / cfg.amostrasPing });
  }
  if (cancelar?.aborted) throw new TesteCancelado();

  const download = await fase('download', t.baixar, cfg, aoProgredir, cancelar);
  const upload = await fase('upload', t.enviar, cfg, aoProgredir, cancelar);
  return { download_mbps: download, upload_mbps: upload, latencia_ms: mediana(pings), jitter_ms: jitter(pings) };
}

/** Um ping com limite de tempo; cancelar o teste também o interrompe. */
async function pingar(t: Transporte, cfg: Config, cancelar?: AbortSignal): Promise<number> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), cfg.pingTimeoutMs);
  const cancelou = () => ctrl.abort();
  cancelar?.addEventListener('abort', cancelou, { once: true });
  try {
    return await t.ping(ctrl.signal);
  } catch {
    throw cancelar?.aborted ? new TesteCancelado() : new ServidorIndisponivel();
  } finally {
    clearTimeout(timer);
    cancelar?.removeEventListener('abort', cancelou);
  }
}

async function fase(
  etapa: 'download' | 'upload',
  conexao: Transporte['baixar'],
  cfg: Config,
  aoProgredir: (p: Progresso) => void,
  cancelar?: AbortSignal,
): Promise<number> {
  const ctrl = new AbortController();
  const inicio = cfg.agora();
  let total = 0;
  let referencia: Amostra | null = null; // 1ª amostra depois da aceleração do TCP: a janela vai dela até a última
  let ultima: Amostra = { t: 0, bytes: 0 };
  let falhas = 0;
  let falha = false;
  let ultimoAviso = -PASSO_PROGRESSO_MS;
  let acordar: () => void = () => undefined;
  const interrompido = new Promise<void>((r) => (acordar = r));
  cancelar?.addEventListener('abort', () => acordar(), { once: true });
  const velocidade = () => (referencia ? velocidadeNaJanela([referencia, ultima], 0) : 0);

  const mover = (bytes: number) => {
    total += bytes;
    const t = cfg.agora() - inicio;
    ultima = { t, bytes: total };
    if (!referencia && t >= cfg.descartarMs) referencia = ultima;
    if (t - ultimoAviso >= PASSO_PROGRESSO_MS) {
      ultimoAviso = t;
      aoProgredir({ etapa, fracao: Math.min(1, t / cfg.duracaoMs), mbps: velocidade() });
    }
  };

  const tarefas = Array.from({ length: cfg.conexoes }, () =>
    conexao(ctrl.signal, mover).catch(() => {
      if (ctrl.signal.aborted) return;
      falhas += 1; // uma conexão que cai (rede instável) não derruba o teste; todas caírem = servidor com problema
      if (falhas === cfg.conexoes) {
        falha = true;
        acordar();
      }
    }),
  );

  await Promise.race([cfg.dormir(cfg.duracaoMs), interrompido]);
  ctrl.abort();
  await Promise.allSettled(tarefas);

  if (cancelar?.aborted) throw new TesteCancelado();
  const final = velocidade();
  if (falha || final <= 0) throw new ServidorIndisponivel(); // nada chegou: não é um resultado
  aoProgredir({ etapa, fracao: 1 });
  return final;
}
