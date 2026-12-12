import { medir, ServidorIndisponivel, TesteCancelado, type Transporte } from './medir';

function ambiente() {
  const relogio = { t: 0 };
  const cfg = {
    amostrasPing: 4,
    conexoes: 2,
    duracaoMs: 4000,
    descartarMs: 1000,
    agora: () => relogio.t,
    pingTimeoutMs: 50,
    dormir: async () => undefined, // a "fase" termina assim que os blocos falsos foram entregues
  };
  return { relogio, cfg };
}

/** Cada conexão entrega `blocos` pedaços de 1 MB, um a cada 500 ms de relógio falso, e espera o aborto. */
function transporte(relogio: { t: number }, pings: number[], blocos = 8): Transporte {
  let i = 0;
  const transferir = async (sinal: AbortSignal, aoMover: (b: number) => void) => {
    for (let k = 0; k < blocos; k++) {
      relogio.t += 250; // 2 conexões: a cada 500 ms cada uma entregou um bloco
      aoMover(1_000_000);
    }
    await new Promise<void>((r) => sinal.addEventListener('abort', () => r(), { once: true }));
  };
  return { ping: async () => pings[i++ % pings.length], baixar: transferir, enviar: transferir };
}

describe('medir', () => {
  it('calcula latência (mediana), jitter e as velocidades', async () => {
    const { relogio, cfg } = ambiente();
    const r = await medir(transporte(relogio, [99, 10, 20, 12, 14]), cfg, () => undefined);
    expect(r.latencia_ms).toBe(13); // mediana de 10,12,14,20
    expect(r.jitter_ms).toBeCloseTo((10 + 8 + 2) / 3, 5);
    expect(r.download_mbps).toBeGreaterThan(0);
    expect(r.upload_mbps).toBeGreaterThan(0);
  });

  it('avisa o progresso das três etapas', async () => {
    const { relogio, cfg } = ambiente();
    const etapas = new Set<string>();
    await medir(transporte(relogio, [10]), cfg, (p) => etapas.add(p.etapa));
    expect([...etapas]).toEqual(['latencia', 'download', 'upload']);
  });

  it('falha de rede vira ServidorIndisponivel', async () => {
    const { relogio, cfg } = ambiente();
    const t = transporte(relogio, [10]);
    t.ping = async () => {
      throw new Error('certificado vencido');
    };
    await expect(medir(t, cfg, () => undefined)).rejects.toBeInstanceOf(ServidorIndisponivel);
  });

  it('erro numa conexão do download encerra a etapa com ServidorIndisponivel', async () => {
    const { relogio, cfg } = ambiente();
    const t = transporte(relogio, [10]);
    t.baixar = async () => {
      throw new Error('HTTP 500');
    };
    const semFim = { ...cfg, dormir: () => new Promise<void>(() => undefined) };
    await expect(medir(t, semFim, () => undefined)).rejects.toBeInstanceOf(ServidorIndisponivel);
  });

  it('cancelar interrompe com TesteCancelado', async () => {
    const { relogio, cfg } = ambiente();
    const ctrl = new AbortController();
    const t = transporte(relogio, [10]);
    const original = t.ping;
    t.ping = async (sinal) => {
      ctrl.abort();
      return original(sinal);
    };
    await expect(medir(t, cfg, () => undefined, ctrl.signal)).rejects.toBeInstanceOf(TesteCancelado);
  });

  it('cancelar no meio do download interrompe sem esperar a duração', async () => {
    const { relogio, cfg } = ambiente();
    const ctrl = new AbortController();
    const t = transporte(relogio, [10]);
    const baixar = t.baixar;
    t.baixar = async (sinal, aoMover) => {
      setTimeout(() => ctrl.abort(), 0);
      return baixar(sinal, aoMover);
    };
    const semFim = { ...cfg, dormir: () => new Promise<void>(() => undefined) };
    await expect(medir(t, semFim, () => undefined, ctrl.signal)).rejects.toBeInstanceOf(TesteCancelado);
  });

  it('o primeiro ping (aquecimento: DNS e TLS) não entra na latência nem no jitter', async () => {
    const { relogio, cfg } = ambiente();
    const r = await medir(transporte(relogio, [500, 10, 10, 10, 10]), cfg, () => undefined);
    expect(r.latencia_ms).toBe(10);
    expect(r.jitter_ms).toBe(0);
  });

  it('ping que não responde estoura o limite e vira ServidorIndisponivel', async () => {
    const { relogio, cfg } = ambiente();
    const t = transporte(relogio, [10]);
    t.ping = (sinal) => new Promise((_, rej) => sinal.addEventListener('abort', () => rej(new Error('abortado'))));
    await expect(medir(t, cfg, () => undefined)).rejects.toBeInstanceOf(ServidorIndisponivel);
  });

  it('cancelar com um ping parado interrompe na hora', async () => {
    const { relogio, cfg } = ambiente();
    const ctrl = new AbortController();
    const t = transporte(relogio, [10]);
    t.ping = (sinal) => {
      setTimeout(() => ctrl.abort(), 0);
      return new Promise((_, rej) => sinal.addEventListener('abort', () => rej(new Error('abortado'))));
    };
    await expect(medir(t, { ...cfg, pingTimeoutMs: 10_000 }, () => undefined, ctrl.signal)).rejects.toBeInstanceOf(
      TesteCancelado,
    );
  });

  it('medição de 0 Mb/s (nenhum byte chegou) não é resultado: vira ServidorIndisponivel', async () => {
    const { relogio, cfg } = ambiente();
    await expect(medir(transporte(relogio, [10], 0), cfg, () => undefined)).rejects.toBeInstanceOf(ServidorIndisponivel);
  });

  it('uma conexão que cai não derruba o teste se as outras seguem entregando', async () => {
    const { relogio, cfg } = ambiente();
    const t = transporte(relogio, [10]);
    const baixar = t.baixar;
    let chamadas = 0;
    t.baixar = async (sinal, aoMover) => {
      if (chamadas++ === 0) throw new Error('conexão reiniciada');
      return baixar(sinal, aoMover);
    };
    const r = await medir(t, cfg, () => undefined);
    expect(r.download_mbps).toBeGreaterThan(0);
  });
});
