import Constants from 'expo-constants';

import type { MensagemServidor } from '../chat/mensagens';
import { montarUrlWs } from '../chat/socket';
import { File, UploadType } from 'expo-file-system';

import { type ArquivoLocal, extensaoDoMime } from '../chat/anexos';
import { pastaAnexos, pastaDocumentos } from '../chat/cache';
import { idAparelho, lerRefresh, nomeAparelho, useSessao } from '../session/store';
import type { Aparelho, Central, Conexao, Contrato, Documentos, Fatura, IniciarSaida, Pix, Preferencias, SessaoSaida, TesteVelocidade, Tokens } from './tipos';
import { ErroApi } from './tipos';

const extra = (Constants.expoConfig?.extra ?? {}) as { apiUrl?: string; tenantId?: string };
const BASE = extra.apiUrl ?? 'http://localhost:8000';
const TENANT = extra.tenantId ?? 'vips-fibra';

async function bruto<T>(metodo: string, caminho: string, corpo?: unknown, token?: string | null): Promise<T> {
  const resp = await fetch(`${BASE}${caminho}`, {
    method: metodo,
    headers: {
      'Content-Type': 'application/json',
      'X-Tenant': TENANT,
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  });
  if (resp.status === 204) return undefined as T;
  const json: unknown = await resp.json().catch(() => null);
  if (!resp.ok) {
    const codigo = (json as { detail?: { codigo?: string } } | null)?.detail?.codigo ?? 'ERRO';
    throw new ErroApi(resp.status, codigo);
  }
  return json as T;
}

let renovando: Promise<boolean> | null = null;

/** Troca o refresh token por um novo par. Uma renovação por vez, mesmo com várias chamadas em paralelo. */
export async function renovarSessao(): Promise<boolean> {
  renovando ??= (async () => {
    const refresh = await lerRefresh();
    if (!refresh) return false;
    try {
      const t = await bruto<Tokens>('POST', '/v1/auth/renovar', {
        refresh_token: refresh,
        dispositivo: await idAparelho(),
      });
      await useSessao.getState().atualizarTokens(t);
      return true;
    } catch {
      await useSessao.getState().sair(true); // refresh recusado: a sessão já não vale no servidor
      return false;
    } finally {
      renovando = null;
    }
  })();
  return renovando;
}

async function autenticado<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  try {
    return await bruto<T>(metodo, caminho, corpo, useSessao.getState().accessToken);
  } catch (e) {
    if (e instanceof ErroApi && e.status === 401 && (await renovarSessao())) {
      return bruto<T>(metodo, caminho, corpo, useSessao.getState().accessToken);
    }
    throw e;
  }
}

/**
 * POST multipart autenticado com um arquivo local, pelo upload nativo do expo-file-system. O `fetch` global do SDK 58 é o
 * `expo/fetch`, que NÃO aceita `{ uri, name, type }` no FormData (o envio falhava antes de sair do aparelho).
 * Mesma renovação de token do JSON.
 */
async function enviarArquivo<T>(caminho: string, a: ArquivoLocal, campos: Record<string, string>): Promise<T> {
  const tentar = () =>
    new File(a.uri).upload(`${BASE}${caminho}`, {
      httpMethod: 'POST',
      uploadType: UploadType.MULTIPART,
      fieldName: 'file',
      mimeType: a.mime,
      parameters: campos,
      headers: { 'X-Tenant': TENANT, Authorization: `Bearer ${useSessao.getState().accessToken ?? ''}` },
    });
  let resp = await tentar();
  if (resp.status === 401 && (await renovarSessao())) resp = await tentar();
  let json: unknown = null;
  try {
    json = JSON.parse(resp.body);
  } catch {
    // corpo vazio ou não-JSON: só o status importa
  }
  if (resp.status < 200 || resp.status >= 300) {
    throw new ErroApi(resp.status, (json as { detail?: { codigo?: string } } | null)?.detail?.codigo ?? 'ERRO');
  }
  return json as T;
}

/** Baixa uma rota autenticada do BFF para o arquivo `destino` e devolve a uri local. Renova o token uma vez. */
async function baixarProtegido(caminho: string, destino: File): Promise<string> {
  const baixar = () =>
    File.downloadFileAsync(`${BASE}${caminho}`, destino, {
      headers: { 'X-Tenant': TENANT, Authorization: `Bearer ${useSessao.getState().accessToken ?? ''}` },
      idempotent: true,
    });
  try {
    return (await baixar()).uri;
  } catch (e) {
    if (!(await renovarSessao())) throw e; // token vencido: renova e tenta uma vez; senão propaga
    return (await baixar()).uri;
  }
}

/** Baixa um anexo (rota autenticada do BFF) para o cache do app e devolve a uri local. Sem URL pública da mídia. */
export async function baixarAnexoLocal(mensagemId: number, indice: number, mime: string | null): Promise<string> {
  const pasta = pastaAnexos();
  if (!pasta.exists) pasta.create();
  const destino = new File(pasta, `${mensagemId}-${indice}${extensaoDoMime(mime)}`);
  if (destino.exists) return destino.uri;
  return baixarProtegido(`/v1/chat/anexos/${mensagemId}/${indice}`, destino);
}

/**
 * Baixa um PDF de documento (nota ou contrato) para o cache. Nota fiscal não muda, então reaproveita o arquivo;
 * o contrato é baixado de novo a cada abertura (o SGP gera na hora e pode ter mudado).
 */
export async function baixarDocumentoLocal(caminho: string, nomeLocal: string, reutilizar: boolean): Promise<string> {
  const pasta = pastaDocumentos();
  if (!pasta.exists) pasta.create({ intermediates: true, idempotent: true });
  const destino = new File(pasta, nomeLocal);
  if (destino.exists) {
    if (reutilizar) return destino.uri;
    destino.delete();
  }
  return baixarProtegido(caminho, destino);
}

/** GET autenticado que devolve texto puro (ex.: termo de adesão convertido pelo BFF). */
async function lerTexto(caminho: string): Promise<string> {
  const tentar = () =>
    fetch(`${BASE}${caminho}`, { headers: { 'X-Tenant': TENANT, Authorization: `Bearer ${useSessao.getState().accessToken ?? ''}` } });
  let resp = await tentar();
  if (resp.status === 401 && (await renovarSessao())) resp = await tentar();
  if (!resp.ok) {
    const json: unknown = await resp.json().catch(() => null);
    throw new ErroApi(resp.status, (json as { detail?: { codigo?: string } } | null)?.detail?.codigo ?? 'ERRO');
  }
  return resp.text();
}

export const caminhoNota = (contratoId: number, notaId: string) =>
  `/v1/contratos/${contratoId}/notas/${encodeURIComponent(notaId)}/pdf`;
export const caminhoDocumento = (contratoId: number, tipo: string) =>
  `/v1/contratos/${contratoId}/documentos/${encodeURIComponent(tipo)}`;

export const api = {
  registrarPush: (token: string, plataforma: 'android' | 'ios') =>
    autenticado<void>('PUT', '/v1/push/token', { token, plataforma }),
  removerPush: () => autenticado<void>('DELETE', '/v1/push/token'),
  notificacoes: () => autenticado<Central>('GET', '/v1/notificacoes'),
  marcarLidas: (corpo: { ids?: string[]; todas?: boolean }) =>
    autenticado<void>('POST', '/v1/notificacoes/lidas', corpo),
  preferencias: () => autenticado<Preferencias>('GET', '/v1/notificacoes/preferencias'),
  definirPreferencias: (p: Preferencias) => autenticado<Preferencias>('PUT', '/v1/notificacoes/preferencias', p),
  iniciar: (documento: string) => bruto<IniciarSaida>('POST', '/v1/auth/iniciar', { documento }),
  enviarCodigo: (desafio: string, contatoId: number) =>
    bruto<void>('POST', '/v1/auth/enviar-codigo', { desafio, contato_id: contatoId }),
  verificar: async (desafio: string, codigo: string) =>
    bruto<SessaoSaida>('POST', '/v1/auth/verificar', {
      desafio,
      codigo,
      dispositivo: await idAparelho(),
      nome_dispositivo: nomeAparelho(),
    }),
  contratos: () => autenticado<Contrato[]>('GET', '/v1/contratos'),
  chatEnviar: (texto: string, clientMsgId: string) =>
    autenticado<{ ok: boolean }>('POST', '/v1/chat/mensagens', { texto, client_msg_id: clientMsgId }),
  chatAnexar: (a: ArquivoLocal, clientMsgId: string, legenda?: string) =>
    enviarArquivo<{ ok: boolean }>('/v1/chat/anexos', a, { client_msg_id: clientMsgId, ...(legenda ? { legenda } : {}) }),
  chatHistorico: (apos: number) => autenticado<MensagemServidor[]>('GET', `/v1/chat/mensagens?apos=${apos}&limite=100`),
  excluirDados: () => autenticado<void>('DELETE', '/v1/conta/dados'),
  aparelhos: () => autenticado<Aparelho[]>('GET', '/v1/conta/aparelhos'),
  revogarAparelho: (id: string) => autenticado<void>('DELETE', `/v1/conta/aparelhos/${encodeURIComponent(id)}`),
  faturas: (contratoId: number, situacao: 'abertas' | 'pagas') =>
    autenticado<Fatura[]>('GET', `/v1/contratos/${contratoId}/faturas?situacao=${situacao}`),
  pix: (contratoId: number, faturaId: number) =>
    autenticado<Pix>('POST', `/v1/contratos/${contratoId}/faturas/${faturaId}/pix`),
  registrarVelocidade: (
    contratoId: number,
    r: Omit<TesteVelocidade, 'id' | 'em' | 'comodo' | 'sinal_dbm' | 'banda_ghz'> &
      Partial<Pick<TesteVelocidade, 'comodo' | 'sinal_dbm' | 'banda_ghz'>>,
  ) =>
    autenticado<TesteVelocidade>('POST', `/v1/contratos/${contratoId}/velocidade`, r),
  velocidades: (contratoId: number) =>
    autenticado<TesteVelocidade[]>('GET', `/v1/contratos/${contratoId}/velocidade`),
  documentos: (contratoId: number) => autenticado<Documentos>('GET', `/v1/contratos/${contratoId}/documentos`),
  documentoTexto: (contratoId: number, tipo: string) => lerTexto(caminhoDocumento(contratoId, tipo)),
  conexao: (contratoId: number) => autenticado<Conexao>('GET', `/v1/contratos/${contratoId}/conexao`),
};

/** URL do WebSocket do chat (o token NÃO vai na URL: segue no primeiro frame). */
export const urlWebSocketChat = () => montarUrlWs(BASE, TENANT);

export const MENSAGENS: Record<string, string> = {
  DOCUMENTO_INVALIDO: 'CPF ou CNPJ inválido. Confira os números.',
  CODIGO_INVALIDO: 'Código incorreto. Confira e tente de novo.',
  BLOQUEADO_TEMPORARIAMENTE: 'Muitas tentativas. Aguarde 15 minutos e tente novamente.',
  LIMITE_DE_ENVIOS: 'Você já pediu vários códigos. Aguarde alguns minutos.',
  CONTRATOS_CANCELADOS: 'Não encontramos contrato ativo neste documento. Fale com a Vip\'s Fibra.',
  DESAFIO_INVALIDO: 'O tempo para entrar expirou. Comece de novo.',
  ERP_INDISPONIVEL: 'Não conseguimos falar com o sistema agora. Tente em instantes.',
  LIMITE_DE_TENTATIVAS: 'Muitas tentativas por aqui. Aguarde alguns minutos e tente novamente.',
  CANAL_NAO_SUPORTADO: 'Não conseguimos enviar o código por este contato. Escolha outro.',
  OTP_INDISPONIVEL: 'Não conseguimos enviar o código agora. Tente de novo em instantes.',
  APARELHO_NAO_ENCONTRADO: 'Este aparelho já não tem acesso à conta.',
  CHAT_INDISPONIVEL: 'O atendimento pelo app não está disponível agora. Tente em instantes.',
  TIPO_NAO_SUPORTADO: 'Este formato não é aceito. Envie foto (JPEG, PNG ou WebP), PDF ou áudio.',
  ARQUIVO_GRANDE: 'O arquivo é grande demais. O limite é 10 MB (áudio, 5 MB).',
  COTA_DIARIA: 'Você atingiu o limite de arquivos enviados hoje. Tente amanhã ou fale com a Vip\'s Fibra.',
  ANEXO_NAO_ENCONTRADO: 'Este anexo não está mais disponível.',
  DOCUMENTO_INDISPONIVEL: 'Este documento ainda não está disponível. Fale com a Vip\'s Fibra.',
  DOCUMENTO_NAO_ENCONTRADO: 'Não encontramos este documento.',
  LIMITE_DE_DOCUMENTOS: 'Você abriu muitos documentos em pouco tempo. Aguarde um minuto.',
  LIMITE_DE_MENSAGENS: 'Você enviou muitas mensagens em pouco tempo. Aguarde um minuto.',
};

export function mensagemDeErro(e: unknown): string {
  if (e instanceof ErroApi) return MENSAGENS[e.codigo] ?? 'Algo deu errado. Tente novamente.';
  return 'Sem conexão com a internet. Verifique e tente novamente.';
}
