import { fetch as fetchExpo } from 'expo/fetch';

import type { Transporte } from './medir';

const BLOCO_UPLOAD = new Uint8Array(4 * 1024 * 1024); // 4 MB por POST (o corpo da requisição não é comprimido)

/** Servidor de teste no padrão Speedtest (HTTP): latency.txt, random4000x4000.jpg e upload.php. */
export function criarTransporte(base: string): Transporte {
  const url = (arquivo: string) => `${base}/${arquivo}?x=${Math.random().toString(36).slice(2)}`;

  return {
    ping: async () => {
      const t0 = performance.now();
      const r = await fetchExpo(url('latency.txt'), { headers: { 'Cache-Control': 'no-cache' } });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      await r.text();
      return performance.now() - t0;
    },

    baixar: async (sinal, aoMover) => {
      while (!sinal.aborted) {
        const r = await fetchExpo(url('random4000x4000.jpg'), { signal: sinal });
        if (!r.ok || !r.body) throw new Error(`HTTP ${r.status}`);
        const leitor = r.body.getReader();
        for (;;) {
          const { done, value } = await leitor.read();
          if (done) break;
          aoMover(value.byteLength);
        }
      }
    },

    enviar: async (sinal, aoMover) => {
      while (!sinal.aborted) {
        await new Promise<void>((resolve, reject) => {
          const x = new XMLHttpRequest();
          let ultimo = 0;
          x.open('POST', url('upload.php'));
          x.setRequestHeader('Content-Type', 'application/octet-stream');
          x.upload.onprogress = (e) => {
            aoMover(e.loaded - ultimo);
            ultimo = e.loaded;
          };
          x.onload = () => (x.status >= 200 && x.status < 300 ? resolve() : reject(new Error(`HTTP ${x.status}`)));
          x.onerror = () => reject(new Error('rede'));
          x.onabort = () => resolve();
          sinal.addEventListener('abort', () => x.abort(), { once: true });
          x.send(BLOCO_UPLOAD);
        });
      }
    },
  };
}
