import { Directory, Paths } from 'expo-file-system';

/** Anexos baixados do chat ficam só no cache do app (nome = id da mensagem). Sai tudo ao sair e ao excluir os dados. */
export const pastaAnexos = () => new Directory(Paths.cache, 'chat-anexos');

/** Documentos do contrato (notas e termos): subpasta da dos anexos, então saem juntos ao sair e ao excluir os dados. */
export const pastaDocumentos = () => new Directory(pastaAnexos(), 'documentos');

export function limparCacheAnexos(): void {
  try {
    const pasta = pastaAnexos();
    if (pasta.exists) pasta.delete();
  } catch {
    // o cache é só conveniência: falhar em apagar não pode impedir a saída nem a exclusão dos dados
  }
}
