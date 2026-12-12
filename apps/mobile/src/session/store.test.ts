import * as SecureStore from 'expo-secure-store';

import {
  aoSairAvisar,
  ativarBiometria,
  desativarBiometria,
  limparDadosLocais,
  tratarBiometriaInvalidada,
  useSessao,
  verificarBiometria,
} from './store';

const mockApagadas: string[] = [];
const mockLimparCache = jest.fn();
jest.mock('../chat/cache', () => ({ limparCacheAnexos: () => mockLimparCache() }));
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(async (k: string) => { mockApagadas.push(k); }),
  getItemAsync: jest.fn(async () => null),
  setItemAsync: jest.fn(async () => undefined),
}));

beforeEach(() => {
  mockApagadas.length = 0;
  mockLimparCache.mockClear();
});

describe('limparDadosLocais (RF-009 / RN-31)', () => {
  it('apaga TODAS as chaves que o app guarda no aparelho e zera a sessão em memória', async () => {
    useSessao.setState({
      accessToken: 'tok', nome: 'Maria', contratoId: 7,
      contratos: [{ id: 7, situacao: 'ativo', plano: 'x', endereco: null }],
    });
    await limparDadosLocais();
    expect([...mockApagadas].sort()).toEqual(['abby.aparelho', 'abby.bio', 'abby.biometria', 'abby.contrato', 'abby.push-recusado', 'abby.refresh']);
    const e = useSessao.getState();
    expect([e.accessToken, e.nome, e.contratoId, e.contratos]).toEqual([null, null, null, []]);
  });

  it('sair() NÃO apaga o ID do aparelho nem a biometria (só a exclusão de dados apaga)', async () => {
    await useSessao.getState().sair();
    expect(mockApagadas).toEqual(['abby.refresh']);
  });
});

describe('anexos baixados do chat no cache do aparelho', () => {
  it('a exclusão de dados (RF-009) apaga o cache de anexos', async () => {
    await limparDadosLocais();
    expect(mockLimparCache).toHaveBeenCalledTimes(1);
  });

  it('sair() também apaga o cache de anexos (outra pessoa pode usar o aparelho)', async () => {
    await useSessao.getState().sair();
    expect(mockLimparCache).toHaveBeenCalledTimes(1);
  });
});

describe('sair() avisa o servidor (token de push)', () => {
  afterEach(() => {
    aoSairAvisar(null);
    jest.useRealTimers();
  });

  it('chama o aviso antes de limpar a sessão; semServidor pula o aviso', async () => {
    const aviso = jest.fn().mockResolvedValue(undefined);
    aoSairAvisar(aviso);
    await useSessao.getState().sair();
    expect(aviso).toHaveBeenCalledTimes(1);
    await useSessao.getState().sair(true);
    expect(aviso).toHaveBeenCalledTimes(1);
  });

  it('falha do aviso não impede de sair', async () => {
    aoSairAvisar(() => Promise.reject(new Error('sem rede')));
    useSessao.setState({ accessToken: 'tok' });
    await useSessao.getState().sair();
    expect(useSessao.getState().accessToken).toBeNull();
  });

  it('aviso que não responde trava no máximo 3 s', async () => {
    jest.useFakeTimers();
    aoSairAvisar(() => new Promise<void>(() => undefined));
    useSessao.setState({ accessToken: 'tok' });
    const fim = useSessao.getState().sair();
    await jest.advanceTimersByTimeAsync(3000);
    await fim;
    expect(useSessao.getState().accessToken).toBeNull();
  });
});

describe('biometria presa às biometrias do aparelho (RN-04)', () => {
  const getItem = SecureStore.getItemAsync as jest.Mock;
  const setItem = SecureStore.setItemAsync as jest.Mock;

  beforeEach(() => {
    getItem.mockReset().mockResolvedValue(null);
    setItem.mockReset().mockResolvedValue(undefined);
  });

  it('ativar grava um valor protegido por biometria e o sinalizador', async () => {
    expect(await ativarBiometria()).toBe(true);
    const protegida = setItem.mock.calls.find(([k]) => k === 'abby.bio');
    expect(protegida?.[2]).toMatchObject({ requireAuthentication: true });
    expect(setItem).toHaveBeenCalledWith('abby.biometria', '1');
  });

  it('ativar devolve false se o usuário recusar ou o sistema falhar', async () => {
    setItem.mockRejectedValueOnce(new Error('User canceled'));
    expect(await ativarBiometria()).toBe(false);
    expect(setItem).not.toHaveBeenCalledWith('abby.biometria', '1');
  });

  it('verificar: valor presente libera', async () => {
    getItem.mockResolvedValueOnce('segredo');
    expect(await verificarBiometria()).toBe('liberado');
  });

  it('verificar: null significa biometrias alteradas (invalidada)', async () => {
    getItem.mockResolvedValueOnce(null);
    expect(await verificarBiometria()).toBe('invalidada');
  });

  it('verificar: usuário cancelou ou bloqueio = cancelada (não apaga nada)', async () => {
    getItem.mockRejectedValueOnce(new Error('User canceled the authentication'));
    expect(await verificarBiometria()).toBe('cancelada');
  });

  it('invalidada: apaga o refresh e desliga a biometria', async () => {
    mockApagadas.length = 0;
    await tratarBiometriaInvalidada();
    expect(mockApagadas).toEqual(expect.arrayContaining(['abby.refresh', 'abby.bio']));
    expect(setItem).toHaveBeenCalledWith('abby.biometria', '0');
  });

  it('desativar apaga o valor protegido', async () => {
    mockApagadas.length = 0;
    await desativarBiometria();
    expect(mockApagadas).toContain('abby.bio');
    expect(setItem).toHaveBeenCalledWith('abby.biometria', '0');
  });
});
