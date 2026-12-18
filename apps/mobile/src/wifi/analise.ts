/** Análise do Wi-Fi no celular: veredito pelo sinal, banda pela frequência e agrupamento das medições por cômodo. */
import type { TesteVelocidade } from '../api/tipos';

export type Veredito = 'excelente' | 'bom' | 'fraco' | 'ruim';
export type Banda = 2.4 | 5;

export function analisar(sinalDbm: number, frequenciaMhz: number): { veredito: Veredito; banda: Banda; dicas: string[] } {
  const veredito: Veredito = sinalDbm >= -50 ? 'excelente' : sinalDbm >= -60 ? 'bom' : sinalDbm >= -70 ? 'fraco' : 'ruim';
  const banda: Banda = frequenciaMhz < 3000 ? 2.4 : 5; // 6 GHz entra como 5: o BFF só conhece 2,4 e 5
  const fraco = veredito === 'fraco' || veredito === 'ruim';
  const dicas: string[] = [];
  if (fraco) dicas.push('Aproxime-se do roteador ou tire do caminho paredes, espelhos e eletrodomésticos.');
  if (banda === 2.4 && !fraco) dicas.push('Você está na rede de 2,4 GHz. Se o seu roteador tem a rede 5 GHz, ela é mais rápida de perto.');
  if (banda === 5 && fraco) dicas.push('A rede de 5 GHz alcança menos através de paredes. Longe do roteador, a de 2,4 GHz costuma ser melhor.');
  if (dicas.length === 0) dicas.push('O sinal está ótimo neste ponto.');
  return { veredito, banda, dicas };
}

export type LinhaComodo = { comodo: string; teste: TesteVelocidade; destaque: 'melhor' | 'pior' | null };

/** `testes` vem do mais recente ao mais antigo (como o BFF devolve): vale a primeira medição de cada cômodo. */
export function porComodo(testes: TesteVelocidade[]): LinhaComodo[] {
  const vistos = new Map<string, LinhaComodo>();
  for (const teste of testes) {
    const nome = teste.comodo?.trim();
    if (!nome || vistos.has(nome.toLowerCase())) continue;
    vistos.set(nome.toLowerCase(), { comodo: nome, teste, destaque: null });
  }
  const linhas = [...vistos.values()];
  if (linhas.length >= 2) {
    const ordem = [...linhas].sort((a, b) => b.teste.download_mbps - a.teste.download_mbps);
    ordem[0].destaque = 'melhor';
    ordem[ordem.length - 1].destaque = 'pior';
  }
  return linhas;
}

/** Canal do Wi-Fi pela frequência (2,4 e 5 GHz). Sem canal para 6 GHz ou frequência que não cai num canal. */
export function canal(frequenciaMhz: number): number | undefined {
  if (frequenciaMhz === 2484) return 14;
  const n =
    frequenciaMhz >= 2412 && frequenciaMhz <= 2472
      ? (frequenciaMhz - 2407) / 5
      : frequenciaMhz >= 5160 && frequenciaMhz <= 5885
        ? (frequenciaMhz - 5000) / 5
        : undefined;
  return n !== undefined && Number.isInteger(n) ? n : undefined;
}

/** Últimas medições de um cômodo, da mais recente à mais antiga (a ordem em que o BFF devolve). */
export function medicoesDoComodo(testes: TesteVelocidade[], comodo: string, limite = 5): TesteVelocidade[] {
  const chave = comodo.trim().toLowerCase();
  return testes.filter((t) => t.comodo?.trim().toLowerCase() === chave).slice(0, limite);
}
