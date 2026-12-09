import { ErroApi } from '../api/tipos';

/**
 * RF-009: apaga os dados no servidor e, só depois, os do aparelho. Se a sessão já estava inválida (401) a limpeza
 * local segue; qualquer outro erro (rede, 5xx) é propagado SEM limpar nada, para o assinante poder tentar de novo.
 */
export async function excluirDadosDoApp(chamarApi: () => Promise<void>, limparLocal: () => Promise<void>): Promise<void> {
  try {
    await chamarApi();
  } catch (e) {
    if (!(e instanceof ErroApi && e.status === 401)) throw e;
  }
  await limparLocal();
}
