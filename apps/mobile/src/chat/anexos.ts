/** Anexos do chat (RF-051, RN-51). Lógica pura: o servidor valida de novo pelos BYTES; aqui é só a primeira barreira. */

export const MAX_BYTES = 10 * 1024 * 1024;
export const MAX_BYTES_AUDIO = 5 * 1024 * 1024;
export const DURACAO_MAX_AUDIO_S = 180;

export type CategoriaAnexo = 'image' | 'document' | 'audio';
export type ArquivoLocal = { uri: string; nome: string; mime: string; categoria: CategoriaAnexo; bytes?: number; duracaoS?: number };

const MIMES: Record<string, CategoriaAnexo> = {
  'image/jpeg': 'image',
  'image/png': 'image',
  'image/webp': 'image',
  'application/pdf': 'document',
  'audio/mp4': 'audio',
  'audio/x-m4a': 'audio',
  'audio/m4a': 'audio',
  'audio/aac': 'audio',
  'audio/ogg': 'audio',
};

type Motivo = 'tipo' | 'grande' | 'longo' | 'vazio';
export type ResultadoValidacao = { ok: true; categoria: CategoriaAnexo } | { ok: false; motivo: Motivo; mensagem: string };

const MENSAGENS: Record<Motivo, string> = {
  tipo: 'Este formato não é aceito. Envie foto (JPEG, PNG ou WebP), PDF ou áudio.',
  grande: 'O arquivo é grande demais. O limite é 10 MB (áudio, 5 MB).',
  longo: 'O áudio passa de 3 minutos. Grave um áudio mais curto.',
  vazio: 'O arquivo está vazio.',
};

const recusa = (motivo: Motivo): ResultadoValidacao => ({ ok: false, motivo, mensagem: MENSAGENS[motivo] });

/** O tipo vem do MIME informado pelo sistema, nunca do nome do arquivo. Tamanho ausente passa: o servidor decide. */
export function validarAnexoLocal(a: { mime?: string | null; bytes?: number; duracaoS?: number; nome?: string | null }): ResultadoValidacao {
  const categoria = a.mime ? MIMES[a.mime.toLowerCase()] : undefined;
  if (!categoria) return recusa('tipo');
  if (a.bytes !== undefined && a.bytes <= 0) return recusa('vazio');
  if (a.bytes !== undefined && a.bytes > (categoria === 'audio' ? MAX_BYTES_AUDIO : MAX_BYTES)) return recusa('grande');
  if (categoria === 'audio' && a.duracaoS !== undefined && a.duracaoS > DURACAO_MAX_AUDIO_S) return recusa('longo');
  return { ok: true, categoria };
}

export function formatarTamanho(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) return '';
  if (bytes < 1024) return `${bytes} B`;
  const f = (n: number) => n.toFixed(1).replace('.', ',');
  return bytes < 1024 * 1024 ? `${f(bytes / 1024)} KB` : `${f(bytes / (1024 * 1024))} MB`;
}

export function formatarDuracao(segundos: number): string {
  const s = Math.max(0, Math.floor(segundos));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

/** Nome-base saneado, para exibir e para o arquivo em cache. Nunca confie no nome que vem do sistema de arquivos. */
export function nomeSeguro(nome: string | null | undefined): string {
  const base = (nome ?? '').replace(/\\/g, '/').split('/').pop() ?? '';
  const limpo = base.replace(/[^\w.\- ]/g, '_').trim().replace(/^\.+/, '').slice(-80);
  return limpo || 'arquivo';
}

const EXT_DO_MIME: Record<string, string> = {
  'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp', 'application/pdf': '.pdf', 'audio/mp4': '.m4a', 'audio/ogg': '.ogg', 'audio/mpeg': '.mp3',
};

/** Extensão do arquivo em cache, pelo tipo que o servidor informa (nunca pelo nome). */
export const extensaoDoMime = (mime: string | null | undefined): string => EXT_DO_MIME[(mime ?? '').toLowerCase()] ?? '.bin';

export function rotuloAnexo(a: { tipo: string | null; nome?: string | null }): string {
  if (a.tipo === 'image') return 'Foto';
  if (a.tipo === 'audio') return 'Mensagem de voz';
  if (a.tipo === 'document' || a.tipo === 'pix') return a.nome || (a.tipo === 'pix' ? 'Pix' : 'Documento');
  return 'Anexo';
}

const POR_EXTENSAO: Record<string, string> = {
  jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', webp: 'image/webp', pdf: 'application/pdf', m4a: 'audio/mp4', ogg: 'audio/ogg',
};

type AssetDoSistema = { uri: string; fileName?: string | null; name?: string | null; mimeType?: string | null; fileSize?: number | null; size?: number | null };

export type ResultadoEscolha = { ok: true; arquivo: ArquivoLocal } | { ok: false; mensagem: string };

/** Transforma o que o seletor do sistema devolve em um arquivo local validado. Sem MIME, deriva da extensão. */
export function montarArquivoLocal(a: AssetDoSistema): ResultadoEscolha {
  const base = decodeURIComponentSeguro(a.uri.replace(/[?#].*$/, '')).replace(/\\/g, '/').split('/').pop() ?? '';
  const ext = base.includes('.') ? (base.split('.').pop() ?? '').toLowerCase() : '';
  const mime = (a.mimeType || POR_EXTENSAO[ext]) ?? undefined;
  const bytes = a.fileSize ?? a.size ?? undefined;
  const v = validarAnexoLocal({ mime, bytes: bytes ?? undefined });
  if (!v.ok || !mime) return { ok: false, mensagem: v.ok ? MENSAGENS.tipo : v.mensagem };
  const arquivo: ArquivoLocal = { uri: a.uri, nome: nomeSeguro(a.fileName ?? a.name ?? base), mime: mime.toLowerCase(), categoria: v.categoria };
  if (bytes !== undefined && bytes !== null) arquivo.bytes = bytes;
  return { ok: true, arquivo };
}

function decodeURIComponentSeguro(s: string): string {
  try {
    return decodeURIComponent(s);
  } catch {
    return s;
  }
}
