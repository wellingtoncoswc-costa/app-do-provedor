import { type Leitor, type Leitura, lerSinal } from './lerSinal';

/**
 * Lê o sinal agora e a cada `intervaloMs` até chamar a função devolvida. Se a primeira leitura falha (sem permissão,
 * sem Wi-Fi, iPhone), avisa com `undefined` e não repete: repetir pediria a permissão de novo a cada segundo.
 */
export function iniciarAoVivo(leitor: Leitor, aoLer: (leitura: Leitura | undefined) => void, intervaloMs = 1000): () => void {
  let ativo = true;
  let timer: ReturnType<typeof setInterval> | undefined;
  const ler = async () => {
    const leitura = await lerSinal(leitor);
    if (ativo) aoLer(leitura);
    return leitura;
  };
  void ler().then((primeira) => {
    if (ativo && primeira) timer = setInterval(() => void ler(), intervaloMs);
  });
  return () => {
    ativo = false;
    clearInterval(timer);
  };
}
