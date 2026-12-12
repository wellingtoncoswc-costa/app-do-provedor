/** Preferências de notificação (RF-065, RN-63): só as categorias opcionais podem ser desativadas. */
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, AppState, ScrollView, Switch, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, mensagemDeErro } from '../api/client';
import { usePreferencias } from '../api/hooks';
import type { Preferencias } from '../api/tipos';
import { Aviso, Botao, Cabecalho, s } from '../components/ui';
import { ativarNotificacoes, statusPush, type StatusPush } from '../notificacoes/usePush';
import { cores, raio } from '../theme';

const CATEGORIAS: { id: string; titulo: string }[] = [
  { id: 'avisos_gerais', titulo: 'Avisos gerais' },
  { id: 'marketing', titulo: 'Ofertas e novidades' },
];

export default function PreferenciasNotificacoes() {
  const cliente = useQueryClient();
  const prefs = usePreferencias();
  const [erro, setErro] = useState<string | null>(null);
  const [status, setStatus] = useState<StatusPush | null>(null);

  const atualizarStatus = useCallback(() => {
    statusPush().then(setStatus).catch(() => undefined);
  }, []);
  useEffect(() => {
    atualizarStatus();
    const sub = AppState.addEventListener('change', (e) => e === 'active' && atualizarStatus());
    return () => sub.remove();
  }, [atualizarStatus]);

  // Otimista: a chave muda na hora; falhou, volta ao valor anterior. `scope` enfileira as trocas (a última vale).
  const alternar = useMutation({
    scope: { id: 'preferencias' },
    mutationFn: (v: { id: string; valor: boolean }) => api.definirPreferencias({ [v.id]: v.valor }),
    onMutate: async (v) => {
      setErro(null);
      await cliente.cancelQueries({ queryKey: ['preferencias'] });
      const antes = cliente.getQueryData<Preferencias>(['preferencias']);
      cliente.setQueryData<Preferencias>(['preferencias'], { ...antes, [v.id]: v.valor });
      return { antes };
    },
    onError: (e, _v, ctx) => {
      cliente.setQueryData(['preferencias'], ctx?.antes);
      setErro(mensagemDeErro(e));
    },
    onSettled: () => cliente.invalidateQueries({ queryKey: ['preferencias'] }),
  });

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.surface }}>
      <Cabecalho titulo="Preferências" />
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 12 }}>
        {erro && <Aviso texto={erro} tipo="erro" />}
        {status && status !== 'ativo' && (
          <View style={{ gap: 8 }}>
            <Aviso texto="As notificações estão desligadas neste aparelho. Você não recebe avisos de fatura nem respostas do suporte fora do app." />
            <Botao
              titulo={status === 'negado' ? 'Abrir ajustes do aparelho' : 'Ativar notificações'}
              onPress={() => void ativarNotificacoes().finally(atualizarStatus)}
            />
          </View>
        )}
        {prefs.isPending && <ActivityIndicator accessibilityLabel="Carregando preferências" color={cores.primary} />}
        {prefs.isError && <Aviso texto={mensagemDeErro(prefs.error)} tipo="erro" />}
        {prefs.data && (
          <View style={{ backgroundColor: cores.surface, borderRadius: raio.xl, paddingHorizontal: 16 }}>
            {CATEGORIAS.map((c, i) => (
              <View
                key={c.id}
                style={{ minHeight: 56, flexDirection: 'row', alignItems: 'center', borderBottomWidth: i === CATEGORIAS.length - 1 ? 0 : 1, borderBottomColor: cores.divider }}
              >
                <Text style={[s.texto, { flex: 1, fontSize: 15 }]}>{c.titulo}</Text>
                <Switch
                  accessibilityLabel={c.titulo}
                  value={prefs.data[c.id] ?? true}
                  onValueChange={(valor) => alternar.mutate({ id: c.id, valor })}
                />
              </View>
            ))}
          </View>
        )}
        <Text style={s.textoMudo}>Avisos de fatura, de segurança e as respostas do suporte não podem ser desativados.</Text>
      </ScrollView>
    </SafeAreaView>
  );
}
