import { useQuery } from '@tanstack/react-query';

import { useSessao } from '../session/store';
import { api } from './client';

export function useContratoAtual() {
  const { contratos, contratoId } = useSessao();
  return contratos.find((c) => c.id === contratoId) ?? null;
}

export function useAparelhos() {
  return useQuery({ queryKey: ['aparelhos'], queryFn: () => api.aparelhos(), staleTime: 0 });
}

export function useVelocidades() {
  const contratoId = useSessao((e) => e.contratoId);
  return useQuery({
    queryKey: ['velocidades', contratoId],
    queryFn: () => api.velocidades(contratoId as number),
    enabled: contratoId !== null,
  });
}

export function useCentral() {
  return useQuery({ queryKey: ['notificacoes'], queryFn: () => api.notificacoes(), staleTime: 0 }); // atualizada pelo push recebido e ao abrir a tela
}

export function usePreferencias() {
  return useQuery({ queryKey: ['preferencias'], queryFn: () => api.preferencias(), staleTime: 0 });
}

export function useFaturas(situacao: 'abertas' | 'pagas') {
  const contratoId = useSessao((e) => e.contratoId);
  return useQuery({
    queryKey: ['faturas', contratoId, situacao],
    queryFn: () => api.faturas(contratoId as number, situacao),
    enabled: contratoId !== null,
  });
}

export function useDocumentos() {
  const contratoId = useSessao((e) => e.contratoId);
  return useQuery({
    queryKey: ['documentos', contratoId],
    queryFn: () => api.documentos(contratoId as number),
    enabled: contratoId !== null,
  });
}

export function useConexao() {
  const contratoId = useSessao((e) => e.contratoId);
  return useQuery({
    queryKey: ['conexao', contratoId],
    queryFn: () => api.conexao(contratoId as number),
    enabled: contratoId !== null,
    staleTime: 30_000,
  });
}
