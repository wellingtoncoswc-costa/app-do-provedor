/** Lógica pura da tela de Documentos (T10): rótulos e nomes de arquivo seguros. */
import type { NotaFiscal } from '../api/tipos';
import { formatarMoeda, mesAno } from '../lib/format';

const NOTAS_NA_TELA = 2;
/** Mesma lista fechada do BFF (RN-21). Cancelamento, fidelidade e privacidade nunca são pedidos. */
const TIPOS_CONTRATO = ['contrato', 'termoadesao', 'termocomodato'];

export const rotuloNota = (n: NotaFiscal) => `Nota fiscal · ${mesAno(n.emissao)}`;

export const detalheNota = (n: NotaFiscal) => `Nº ${String(n.numero).padStart(6, '0')} · ${formatarMoeda(n.valor)}`;

export const notasVisiveis = (notas: NotaFiscal[], todas: boolean) => (todas ? notas : notas.slice(0, NOTAS_NA_TELA));

/** O id vem do servidor: só letras, números e hífen entram no nome do arquivo (sem `/`, `..` nem quebra de linha). */
export const nomeArquivoNota = (id: string) => `nota-${id.replace(/[^A-Za-z0-9-]/g, '')}.pdf`;

export function nomeArquivoDocumento(tipo: string): string {
  if (!TIPOS_CONTRATO.includes(tipo)) throw new Error('tipo de documento desconhecido');
  return `doc-${tipo}.pdf`;
}
