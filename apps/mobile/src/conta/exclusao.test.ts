import { ErroApi } from '../api/tipos';
import { excluirDadosDoApp } from './exclusao';

describe('excluirDadosDoApp (RF-009)', () => {
  it('apaga no servidor e DEPOIS limpa o armazenamento local, nessa ordem', async () => {
    const ordem: string[] = [];
    await excluirDadosDoApp(
      async () => { ordem.push('servidor'); },
      async () => { ordem.push('local'); },
    );
    expect(ordem).toEqual(['servidor', 'local']);
  });

  it('sessão já inválida (401) não impede a limpeza local: os dados do aparelho têm que sair', async () => {
    const limpar = jest.fn(async () => undefined);
    await excluirDadosDoApp(async () => { throw new ErroApi(401, 'SESSAO_INVALIDA'); }, limpar);
    expect(limpar).toHaveBeenCalledTimes(1);
  });

  it.each([
    ['rede fora', new TypeError('Network request failed')],
    ['erro 500', new ErroApi(500, 'ERRO')],
    ['erro 503', new ErroApi(503, 'ERP_INDISPONIVEL')],
    ['sem permissão', new ErroApi(403, 'TENANT_INCORRETO')],
  ])('%s: propaga o erro e NÃO limpa o local (o assinante poderá tentar de novo)', async (_nome, erro) => {
    const limpar = jest.fn(async () => undefined);
    await expect(excluirDadosDoApp(async () => { throw erro; }, limpar)).rejects.toBe(erro);
    expect(limpar).not.toHaveBeenCalled();
  });
});
