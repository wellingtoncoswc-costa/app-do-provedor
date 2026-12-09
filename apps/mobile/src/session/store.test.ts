import { limparDadosLocais, useSessao } from './store';

const mockApagadas: string[] = [];
jest.mock('expo-secure-store', () => ({
  deleteItemAsync: jest.fn(async (k: string) => { mockApagadas.push(k); }),
  getItemAsync: jest.fn(async () => null),
  setItemAsync: jest.fn(async () => undefined),
}));

beforeEach(() => { mockApagadas.length = 0; });

describe('limparDadosLocais (RF-009 / RN-31)', () => {
  it('apaga TODAS as chaves que o app guarda no aparelho e zera a sessão em memória', async () => {
    useSessao.setState({
      accessToken: 'tok', nome: 'Maria', contratoId: 7,
      contratos: [{ id: 7, situacao: 'ativo', plano: 'x', endereco: null }],
    });
    await limparDadosLocais();
    expect([...mockApagadas].sort()).toEqual(['abby.aparelho', 'abby.biometria', 'abby.contrato', 'abby.refresh']);
    const e = useSessao.getState();
    expect([e.accessToken, e.nome, e.contratoId, e.contratos]).toEqual([null, null, null, []]);
  });

  it('sair() NÃO apaga o ID do aparelho nem a biometria (só a exclusão de dados apaga)', async () => {
    await useSessao.getState().sair();
    expect(mockApagadas).toEqual(['abby.refresh']);
  });
});
