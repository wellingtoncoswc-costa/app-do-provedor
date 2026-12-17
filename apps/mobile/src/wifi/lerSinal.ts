/** Lê o sinal (dBm) e a frequência (MHz) do Wi-Fi conectado. Só o Android expõe isso; qualquer falha vira `undefined`. */
export type Leitor = {
  plataforma: string;
  permitir: () => Promise<boolean>;
  sinal: () => Promise<number>;
  frequencia: () => Promise<number>;
};

export type Leitura = { sinalDbm: number; frequenciaMhz: number };

export async function lerSinal(l: Leitor): Promise<Leitura | undefined> {
  if (l.plataforma !== 'android') return undefined;
  try {
    if (!(await l.permitir())) return undefined;
    const sinalDbm = await l.sinal();
    const frequenciaMhz = await l.frequencia();
    // Sem Wi-Fi o Android devolve 0 ou -127: valores que não são medição.
    if (!(sinalDbm < 0 && sinalDbm > -100 && frequenciaMhz > 0)) return undefined;
    return { sinalDbm, frequenciaMhz };
  } catch {
    return undefined;
  }
}
