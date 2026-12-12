/** Preferências de notificação (RF-065, RN-63): só as categorias opcionais podem ser desativadas. */
import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { ActivityIndicator, ScrollView, Switch, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, mensagemDeErro } from '../api/client';
import { usePreferencias } from '../api/hooks';
import { Aviso, Cabecalho, s } from '../components/ui';
import { cores, raio } from '../theme';

const CATEGORIAS: { id: string; titulo: string }[] = [
  { id: 'avisos_gerais', titulo: 'Avisos gerais' },
  { id: 'marketing', titulo: 'Ofertas e novidades' },
];

export default function PreferenciasNotificacoes() {
  const cliente = useQueryClient();
  const prefs = usePreferencias();
  const [erro, setErro] = useState<string | null>(null);

  async function alternar(id: string, valor: boolean) {
    setErro(null);
    try {
      cliente.setQueryData(['preferencias'], await api.definirPreferencias({ [id]: valor }));
    } catch (e) {
      setErro(mensagemDeErro(e));
    }
  }

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.surface }}>
      <Cabecalho titulo="Preferências" />
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 12 }}>
        {erro && <Aviso texto={erro} tipo="erro" />}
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
                  onValueChange={(v) => void alternar(c.id, v)}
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
