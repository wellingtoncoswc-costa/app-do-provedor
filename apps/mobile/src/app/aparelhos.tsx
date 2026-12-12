/**
 * Aparelhos com acesso à conta (RF-008, RN-06): até 5 por documento. Remover um aparelho encerra a sessão dele
 * na hora; remover o aparelho atual equivale a sair.
 */
import { useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { ActivityIndicator, Alert, ScrollView, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, mensagemDeErro } from '../api/client';
import { useAparelhos } from '../api/hooks';
import type { Aparelho } from '../api/tipos';
import { Aviso, Botao, Cabecalho, Cartao, Selo, s } from '../components/ui';
import { formatarUltimoUso } from '../lib/format';
import { useSessao } from '../session/store';
import { cores, fontes } from '../theme';

export default function Aparelhos() {
  const lista = useAparelhos();
  const queryClient = useQueryClient();
  const sair = useSessao((e) => e.sair);
  const [removendo, setRemovendo] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  async function remover(a: Aparelho) {
    setErro(null);
    setRemovendo(a.id);
    try {
      await api.revogarAparelho(a.id);
      if (a.atual) {
        await sair(true); // o servidor acabou de revogar este aparelho
        router.replace('/login');
        return;
      }
      await queryClient.invalidateQueries({ queryKey: ['aparelhos'] });
    } catch (e) {
      setErro(mensagemDeErro(e));
    } finally {
      setRemovendo(null);
    }
  }

  function confirmar(a: Aparelho) {
    Alert.alert(
      a.atual ? 'Sair deste aparelho?' : `Remover ${a.nome}?`,
      a.atual
        ? 'Você precisará entrar de novo com o código.'
        : 'Esse aparelho perde o acesso à sua conta agora. Para voltar, ele precisará entrar com um código.',
      [
        { text: 'Cancelar', style: 'cancel' },
        { text: a.atual ? 'Sair' : 'Remover', style: 'destructive', onPress: () => void remover(a) },
      ],
    );
  }

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.surface }}>
      <Cabecalho titulo="Aparelhos com acesso" />
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 12 }}>
        <Text style={[s.textoMudo, { fontSize: 14 }]}>
          Estes aparelhos estão conectados à sua conta (até 5). Não reconhece algum? Remova-o.
        </Text>
        {erro && <Aviso texto={erro} tipo="erro" />}
        {lista.isPending && <ActivityIndicator accessibilityLabel="Carregando aparelhos" color={cores.primary} />}
        {lista.isError && (
          <>
            <Aviso texto={mensagemDeErro(lista.error)} tipo="erro" />
            <Botao titulo="Tentar de novo" variante="secundario" onPress={() => void lista.refetch()} />
          </>
        )}
        {lista.data?.map((a) => (
          <Cartao key={a.id}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <Text style={{ fontFamily: fontes.titulo, fontSize: 16, color: cores.navy900, flexShrink: 1 }}>{a.nome}</Text>
              {a.atual && <Selo texto="Este aparelho" tipo="info" />}
            </View>
            <Text style={[s.textoMudo, { marginTop: 4 }]}>Último uso: {formatarUltimoUso(a.ultimo_uso)}</Text>
            <Botao
              titulo={a.atual ? 'Sair deste aparelho' : 'Remover'}
              variante="secundario"
              carregando={removendo === a.id}
              desabilitado={removendo !== null}
              onPress={() => confirmar(a)}
              estilo={{ marginTop: 12 }}
            />
          </Cartao>
        ))}
      </ScrollView>
    </SafeAreaView>
  );
}
