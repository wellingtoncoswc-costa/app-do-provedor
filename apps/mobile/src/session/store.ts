/**
 * Sessão do assinante. O refresh token e o ID do aparelho ficam no SecureStore
 * (Keychain/Keystore, RNF-007); o access token só em memória.
 */
import * as Crypto from 'expo-crypto';
import * as Device from 'expo-device';
import * as SecureStore from 'expo-secure-store';
import { create } from 'zustand';

import { limparCacheAnexos } from '../chat/cache';

import type { Contrato, SessaoSaida, Tokens } from '../api/tipos';

const CHAVE_REFRESH = 'abby.refresh';
const CHAVE_APARELHO = 'abby.aparelho';
const CHAVE_CONTRATO = 'abby.contrato';
const CHAVE_BIOMETRIA = 'abby.biometria';
// Valor aleatório protegido por biometria (`requireAuthentication`): o sistema o invalida se as biometrias mudarem (RN-04).
const CHAVE_BIO = 'abby.bio';
export const CHAVE_PUSH_RECUSADO = 'abby.push-recusado'; // o assinante disse "agora não" ao aviso antes do diálogo do sistema

type Estado = {
  pronto: boolean;
  accessToken: string | null;
  nome: string | null;
  contratos: Contrato[];
  contratoId: number | null;
  iniciarSessao: (s: SessaoSaida) => Promise<void>;
  atualizarTokens: (t: Tokens) => Promise<void>;
  escolherContrato: (id: number) => Promise<void>;
  /** `semServidor`: a sessão já morreu no servidor (revogada/expirada), não há o que avisar a ele. */
  sair: (semServidor?: boolean) => Promise<void>;
  marcarPronto: () => void;
};

type AoSair = () => Promise<void>;
let aoSair: AoSair | null = null;
/** Quem precisa avisar o servidor antes de a sessão acabar (ex.: tirar o token de push). Evita ciclo de import. */
export function aoSairAvisar(fn: AoSair | null): void {
  aoSair = fn;
}

/** Espera `fn`, mas no máximo 3 s: sem rede, sair do app não pode travar. */
async function comLimite(fn: AoSair): Promise<void> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const limite = new Promise<void>((resolve) => {
    timer = setTimeout(resolve, 3000);
  });
  try {
    await Promise.race([fn().catch(() => undefined), limite]);
  } finally {
    clearTimeout(timer);
  }
}

export const useSessao = create<Estado>((set) => ({
  pronto: false,
  accessToken: null,
  nome: null,
  contratos: [],
  contratoId: null,
  iniciarSessao: async (s) => {
    await SecureStore.setItemAsync(CHAVE_REFRESH, s.refresh_token);
    const salvo = Number(await SecureStore.getItemAsync(CHAVE_CONTRATO));
    const padrao = s.contratos.find((c) => c.id === salvo)?.id ?? (s.contratos.length === 1 ? s.contratos[0].id : null);
    set({ accessToken: s.access_token, nome: s.nome, contratos: s.contratos, contratoId: padrao });
  },
  atualizarTokens: async (t) => {
    await SecureStore.setItemAsync(CHAVE_REFRESH, t.refresh_token);
    set({ accessToken: t.access_token });
  },
  escolherContrato: async (id) => {
    await SecureStore.setItemAsync(CHAVE_CONTRATO, String(id)); // RN-05: lembra o último contrato
    set({ contratoId: id });
  },
  sair: async (semServidor = false) => {
    if (!semServidor && aoSair) await comLimite(aoSair);
    await SecureStore.deleteItemAsync(CHAVE_REFRESH);
    limparCacheAnexos();
    set({ accessToken: null, nome: null, contratos: [], contratoId: null });
  },
  marcarPronto: () => set({ pronto: true }),
}));

/**
 * RF-009 / RN-31: apaga TUDO que o app guarda neste aparelho (sessão, ID do aparelho, contrato escolhido e a
 * preferência de biometria) e zera a sessão em memória. `sair()` não faz isso: só apaga o refresh.
 */
export async function limparDadosLocais(): Promise<void> {
  await Promise.all([CHAVE_REFRESH, CHAVE_APARELHO, CHAVE_CONTRATO, CHAVE_BIOMETRIA, CHAVE_BIO, CHAVE_PUSH_RECUSADO].map((k) => SecureStore.deleteItemAsync(k)));
  limparCacheAnexos(); // fotos, PDFs e áudios do chat baixados para o cache também são dados do app
  useSessao.setState({ accessToken: null, nome: null, contratos: [], contratoId: null });
}

export async function lerRefresh(): Promise<string | null> {
  return SecureStore.getItemAsync(CHAVE_REFRESH);
}

/** Nome mostrado na lista de aparelhos da conta (RF-008). Só o nome que o usuário deu ao celular ou o modelo. */
export function nomeAparelho(): string {
  return Device.deviceName ?? Device.modelName ?? 'Aparelho';
}

/** ID estável do aparelho, usado para prender o refresh token a este celular. */
export async function idAparelho(): Promise<string> {
  const existente = await SecureStore.getItemAsync(CHAVE_APARELHO);
  if (existente) return existente;
  const novo = Crypto.randomUUID();
  await SecureStore.setItemAsync(CHAVE_APARELHO, novo);
  return novo;
}

export async function biometriaAtiva(): Promise<boolean> {
  return (await SecureStore.getItemAsync(CHAVE_BIOMETRIA)) === '1';
}

export type ResultadoBiometria = 'liberado' | 'invalidada' | 'cancelada';

/** O sistema pede a biometria na gravação (Android) e na leitura. Devolve false se o usuário recusou ou não deu. */
export async function ativarBiometria(): Promise<boolean> {
  try {
    await SecureStore.setItemAsync(CHAVE_BIO, Crypto.randomUUID(), {
      requireAuthentication: true,
      authenticationPrompt: 'Confirme para ativar',
    });
    await SecureStore.setItemAsync(CHAVE_BIOMETRIA, '1');
    return true;
  } catch {
    await SecureStore.deleteItemAsync(CHAVE_BIO).catch(() => undefined);
    return false;
  }
}

export async function desativarBiometria(): Promise<void> {
  await SecureStore.deleteItemAsync(CHAVE_BIO);
  await SecureStore.setItemAsync(CHAVE_BIOMETRIA, '0');
}

/** `null` = o sistema invalidou o valor (digital nova, rosto alterado): a RN-04 manda derrubar a sessão. */
export async function verificarBiometria(): Promise<ResultadoBiometria> {
  try {
    const v = await SecureStore.getItemAsync(CHAVE_BIO, {
      requireAuthentication: true,
      authenticationPrompt: 'Entrar no app',
    });
    return v ? 'liberado' : 'invalidada';
  } catch {
    return 'cancelada'; // cancelou, bloqueio por tentativas, sem biometria: não é motivo para apagar a sessão
  }
}

/** Biometrias do aparelho mudaram: apaga a sessão guardada e desliga a biometria (volta ao código por WhatsApp/e-mail). */
export async function tratarBiometriaInvalidada(): Promise<void> {
  await SecureStore.deleteItemAsync(CHAVE_REFRESH);
  await desativarBiometria();
}
