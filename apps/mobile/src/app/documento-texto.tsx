/** Termo exibido como texto (o BFF converte o HTML do SGP): nada de HTML nem script chega ao app. */
import { useQuery } from '@tanstack/react-query';
import { useLocalSearchParams } from 'expo-router';
import { ActivityIndicator, ScrollView, Text } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, mensagemDeErro } from '../api/client';
import { Aviso, Botao, Cabecalho, s } from '../components/ui';
import { useSessao } from '../session/store';
import { cores } from '../theme';

export default function DocumentoTexto() {
  const { tipo, titulo } = useLocalSearchParams<{ tipo: string; titulo: string }>();
  const contratoId = useSessao((e) => e.contratoId);
  const texto = useQuery({
    queryKey: ['documento-texto', contratoId, tipo],
    queryFn: () => api.documentoTexto(contratoId as number, String(tipo)),
    enabled: contratoId !== null && !!tipo,
    staleTime: 0,
  });

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.surface }}>
      <Cabecalho titulo={titulo ? String(titulo) : 'Documento'} />
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 12 }}>
        {texto.isPending && <ActivityIndicator accessibilityLabel="Carregando documento" color={cores.primary} />}
        {texto.isError && (
          <>
            <Aviso texto={mensagemDeErro(texto.error)} tipo="erro" />
            <Botao titulo="Tentar de novo" variante="secundario" onPress={() => void texto.refetch()} />
          </>
        )}
        {texto.data && <Text selectable style={[s.texto, { fontSize: 14, lineHeight: 21 }]}>{texto.data}</Text>}
      </ScrollView>
    </SafeAreaView>
  );
}
