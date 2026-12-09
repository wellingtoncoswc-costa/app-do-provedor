import Constants from 'expo-constants';

import type { MensagemServidor } from '../chat/mensagens';
import { montarUrlWs } from '../chat/socket';
import { idAparelho, lerRefresh, nomeAparelho, useSessao } from '../session/store';
import type { Aparelho, Conexao, Contrato, Fatura, IniciarSaida, Pix, SessaoSaida, Tokens } from './tipos';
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
      await useSessao.getState().sair();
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

export const api = {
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
  chatHistorico: (apos: number) => autenticado<MensagemServidor[]>('GET', `/v1/chat/mensagens?apos=${apos}&limite=100`),
  excluirDados: () => autenticado<void>('DELETE', '/v1/conta/dados'),
  aparelhos: () => autenticado<Aparelho[]>('GET', '/v1/conta/aparelhos'),
  revogarAparelho: (id: string) => autenticado<void>('DELETE', `/v1/conta/aparelhos/${encodeURIComponent(id)}`),
  faturas: (contratoId: number, situacao: 'abertas' | 'pagas') =>
    autenticado<Fatura[]>('GET', `/v1/contratos/${contratoId}/faturas?situacao=${situacao}`),
  pix: (contratoId: number, faturaId: number) =>
    autenticado<Pix>('POST', `/v1/contratos/${contratoId}/faturas/${faturaId}/pix`),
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
  LIMITE_DE_MENSAGENS: 'Você enviou muitas mensagens em pouco tempo. Aguarde um minuto.',
};

export function mensagemDeErro(e: unknown): string {
  if (e instanceof ErroApi) return MENSAGENS[e.codigo] ?? 'Algo deu errado. Tente novamente.';
  return 'Sem conexão com a internet. Verifique e tente novamente.';
}
