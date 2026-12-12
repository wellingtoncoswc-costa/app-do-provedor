export type Destino = 'fatura' | 'suporte' | 'notificacoes';

const DESTINOS: Destino[] = ['fatura', 'suporte', 'notificacoes'];

/** O `data` do push vem da rede: só aceita os destinos conhecidos; qualquer outra coisa abre a central. */
export function destinoDaNotificacao(dados: unknown): Destino {
  const d = (dados as { destino?: unknown } | undefined)?.destino;
  return DESTINOS.find((x) => x === d) ?? 'notificacoes';
}

export function rotaDoDestino(d: Destino): '/faturas' | '/suporte' | '/notificacoes' {
  return d === 'fatura' ? '/faturas' : d === 'suporte' ? '/suporte' : '/notificacoes';
}

/** Idade curta da notificação (`criadaEm` em segundos, como o BFF devolve). */
export function quando(criadaEm: number, agora: number = Date.now()): string {
  const seg = Math.max(0, Math.floor(agora / 1000 - criadaEm));
  if (seg < 60) return 'agora';
  if (seg < 3600) return `há ${Math.floor(seg / 60)} min`;
  if (seg < 86400) return `há ${Math.floor(seg / 3600)} h`;
  if (seg < 7 * 86400) return `há ${Math.floor(seg / 86400)} d`;
  const d = new Date(criadaEm * 1000);
  return `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}`;
}
