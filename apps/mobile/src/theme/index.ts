import tokens from './tokens.json';

export const cores = tokens.color;
export const raio = tokens.radius;
export const espaco = tokens.spacing;
export const tamanho = tokens.size;

export const fontes = {
  titulo: 'Poppins_600SemiBold',
  tituloForte: 'Poppins_700Bold',
  texto: 'Inter_400Regular',
  textoMedio: 'Inter_500Medium',
  textoForte: 'Inter_600SemiBold',
} as const;

export const sombraCartao = {
  shadowColor: '#062A55',
  shadowOpacity: 0.08,
  shadowRadius: 14,
  shadowOffset: { width: 0, height: 4 },
  elevation: 2,
} as const;
