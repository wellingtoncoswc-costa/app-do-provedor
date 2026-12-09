/** Estado do chat do app (RF-050, RF-053). Lógica pura, sem React nem rede: testada em mensagens.test.ts. */
import type { ArquivoLocal } from './anexos';

export type Autor = 'cliente' | 'ia' | 'atendente';
/** Anexo como o BFF o devolve: sem URL. O arquivo vem por rota autenticada (`/v1/chat/anexos/{mensagem}/{indice}`). */
export type Anexo = {
  indice: number;
  tipo: string | null;
  nome: string | null;
  mime: string | null;
  tamanho_bytes: number | null;
  disponivel: boolean;
};
/** Mensagem como o AbbyChat a devolve (ids canônicos). */
export type MensagemServidor = { id: number; autor: Autor; texto: string; criada_em: string | null; anexos: Anexo[] };
/** Mensagem do assinante ainda não confirmada. `clientMsgId` torna o reenvio idempotente no AbbyChat. */
export type Pendente = {
  clientMsgId: string;
  texto: string;
  estado: 'enviando' | 'falhou';
  criadaEm: number;
  anexo?: ArquivoLocal; // guardado para o reenvio (mesmo client_msg_id, mesmo arquivo)
};

export type EstadoChat = { servidor: MensagemServidor[]; pendentes: Pendente[]; carregado: boolean };

export type Acao =
  | { tipo: 'historico'; mensagens: MensagemServidor[] }
  | { tipo: 'enviar'; clientMsgId: string; texto: string; agora: number; anexo?: ArquivoLocal }
  | { tipo: 'enviado'; clientMsgId: string }
  | { tipo: 'falhou'; clientMsgId: string }
  | { tipo: 'reenviar'; clientMsgId: string };

export const ESTADO_INICIAL: EstadoChat = { servidor: [], pendentes: [], carregado: false };

const MARCACOES = new Set(['[Imagem]', '[Documento]', '[Mensagem de voz]']);

/** O servidor grava "[Imagem]" etc. quando não há legenda; com anexo na tela, a marcação não deve aparecer. */
export function textoVisivel(m: MensagemServidor): string {
  return m.anexos.length > 0 && MARCACOES.has(m.texto.trim()) ? '' : m.texto;
}

export function ultimoId(mensagens: MensagemServidor[]): number {
  return mensagens.reduce((max, m) => (m.id > max ? m.id : max), 0);
}

function mesclar(atuais: MensagemServidor[], novas: MensagemServidor[]): MensagemServidor[] {
  const porId = new Map<number, MensagemServidor>();
  for (const m of [...atuais, ...novas]) porId.set(m.id, m);
  return [...porId.values()].sort((a, b) => a.id - b.id);
}

function trocar(pendentes: Pendente[], id: string, estado: Pendente['estado']): Pendente[] {
  return pendentes.map((p) => (p.clientMsgId === id ? { ...p, estado } : p));
}

export function reduzir(e: EstadoChat, a: Acao): EstadoChat {
  switch (a.tipo) {
    case 'historico':
      return { ...e, servidor: mesclar(e.servidor, a.mensagens), carregado: true };
    case 'enviar':
      if (e.pendentes.some((p) => p.clientMsgId === a.clientMsgId)) return e;
      return {
        ...e,
        pendentes: [...e.pendentes, { clientMsgId: a.clientMsgId, texto: a.texto, estado: 'enviando', criadaEm: a.agora, anexo: a.anexo }],
      };
    case 'enviado':
      return { ...e, pendentes: e.pendentes.filter((p) => p.clientMsgId !== a.clientMsgId) };
    case 'falhou':
      return { ...e, pendentes: trocar(e.pendentes, a.clientMsgId, 'falhou') };
    case 'reenviar':
      return { ...e, pendentes: trocar(e.pendentes, a.clientMsgId, 'enviando') };
  }
}

const dois = (n: number) => String(n).padStart(2, '0');

function chaveDia(d: Date): string {
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
}

/** "Hoje", "Ontem" ou dd/mm/aaaa. Datas do AbbyChat vêm sem fuso e valem como horário local. */
export function rotuloDia(iso: string | null, agora: Date): string {
  const d = iso ? new Date(iso) : null;
  if (!d || Number.isNaN(d.getTime())) return '';
  if (chaveDia(d) === chaveDia(agora)) return 'Hoje';
  const ontem = new Date(agora.getFullYear(), agora.getMonth(), agora.getDate() - 1);
  if (chaveDia(d) === chaveDia(ontem)) return 'Ontem';
  return `${dois(d.getDate())}/${dois(d.getMonth() + 1)}/${d.getFullYear()}`;
}

export function horaCurta(iso: string | null): string {
  const d = iso ? new Date(iso) : null;
  if (!d || Number.isNaN(d.getTime())) return '';
  return `${dois(d.getHours())}:${dois(d.getMinutes())}`;
}

export type ItemLista =
  | { tipo: 'dia'; chave: string; rotulo: string }
  | { tipo: 'msg'; chave: string; mensagem: MensagemServidor }
  | { tipo: 'pend'; chave: string; pendente: Pendente };

/** Mensagens em ordem, com um separador de dia quando o dia muda; os pendentes ficam sempre no fim. */
export function itensDaLista(e: EstadoChat, agora: Date): ItemLista[] {
  const itens: ItemLista[] = [];
  let diaAtual = '';
  for (const m of e.servidor) {
    const d = m.criada_em ? new Date(m.criada_em) : null;
    if (d && !Number.isNaN(d.getTime()) && chaveDia(d) !== diaAtual) {
      diaAtual = chaveDia(d);
      itens.push({ tipo: 'dia', chave: `dia-${diaAtual}`, rotulo: rotuloDia(m.criada_em, agora) });
    }
    itens.push({ tipo: 'msg', chave: `msg-${m.id}`, mensagem: m });
  }
  for (const p of e.pendentes) itens.push({ tipo: 'pend', chave: `pend-${p.clientMsgId}`, pendente: p });
  return itens;
}
