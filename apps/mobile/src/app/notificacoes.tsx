/** Central de notificações (RF-064): histórico guardado no servidor, com toque que leva à tela do assunto. */
import { useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useEffect } from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, mensagemDeErro } from '../api/client';
import { useCentral } from '../api/hooks';
import type { Notificacao } from '../api/tipos';
import { Aviso, Botao, Cabecalho, s } from '../components/ui';
import { destinoDaNotificacao, quando, rotaDoDestino } from '../notificacoes/destino';
import { definirNaCentral } from '../notificacoes/usePush';
import { cores, fontes, raio } from '../theme';

export default function Notificacoes() {
  const cliente = useQueryClient();
  const central = useCentral();

  useEffect(() => {
    definirNaCentral(true);
    return () => definirNaCentral(false);
  }, []);

  async function abrir(n: Notificacao) {
    if (!n.lida) {
      await api.marcarLidas({ ids: [n.id] }).catch(() => undefined);
      void cliente.invalidateQueries({ queryKey: ['notificacoes'] });
    }
    const rota = rotaDoDestino(destinoDaNotificacao({ destino: n.destino }));
    if (rota !== '/notificacoes') router.push(rota); // já estamos nela
  }

  async function marcarTodas() {
    await api.marcarLidas({ todas: true }).catch(() => undefined);
    void cliente.invalidateQueries({ queryKey: ['notificacoes'] });
  }

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.surface }}>
      <Cabecalho titulo="Notificações" />
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 10 }}>
        {central.isPending && <ActivityIndicator accessibilityLabel="Carregando notificações" color={cores.primary} />}
        {central.isError && (
          <>
            <Aviso texto={mensagemDeErro(central.error)} tipo="erro" />
            <Botao titulo="Tentar de novo" variante="secundario" onPress={() => void central.refetch()} />
          </>
        )}
        {central.data && central.data.itens.length === 0 && (
          <Text style={[s.textoMudo, { textAlign: 'center', marginTop: 24 }]}>Você ainda não tem notificações.</Text>
        )}
        {central.data && central.data.nao_lidas > 0 && (
          <Pressable accessibilityRole="button" onPress={() => void marcarTodas()} style={{ alignSelf: 'flex-end', minHeight: 36, justifyContent: 'center' }}>
            <Text style={[s.texto, s.forte, { color: cores.primary, fontSize: 13 }]}>Marcar todas como lidas</Text>
          </Pressable>
        )}
        {central.data?.itens.map((n) => (
          <Pressable
            key={n.id}
            accessibilityRole="button"
            accessibilityLabel={`${n.lida ? '' : 'Não lida. '}${n.titulo}. ${n.corpo}`}
            onPress={() => void abrir(n)}
            style={{ backgroundColor: cores.surface, borderRadius: raio.lg, padding: 16, gap: 4, flexDirection: 'row', alignItems: 'flex-start' }}
          >
            <View style={{ width: 10, height: 10, borderRadius: 5, marginTop: 6, marginRight: 10, backgroundColor: n.lida ? 'transparent' : cores.primary }} />
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={{ fontFamily: n.lida ? fontes.textoMedio : fontes.textoForte, fontSize: 15, color: cores.navy900 }}>{n.titulo}</Text>
              <Text style={s.texto}>{n.corpo}</Text>
              <Text style={[s.textoMudo, { fontSize: 12 }]}>{quando(n.criada_em)}</Text>
            </View>
          </Pressable>
        ))}
        <Pressable accessibilityRole="link" onPress={() => router.push('/preferencias-notificacoes')} style={{ minHeight: 44, justifyContent: 'center', alignItems: 'center' }}>
          <Text style={[s.texto, s.forte, { color: cores.primary }]}>Preferências de notificação</Text>
        </Pressable>
      </ScrollView>
    </SafeAreaView>
  );
}
