/**
 * Excluir dados do app (RF-009, RN-31). Apaga sessões e aparelhos no servidor e tudo o que o app guarda neste
 * aparelho; o contrato e o SGP não são afetados. O histórico do chat fica no AbbyChat como registro de atendimento.
 */
import { useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { Alert, Pressable, ScrollView, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, mensagemDeErro } from '../api/client';
import { Aviso, Cabecalho, Cartao, s } from '../components/ui';
import { excluirDadosDoApp } from '../conta/exclusao';
import { limparDadosLocais } from '../session/store';
import { cores, fontes, raio } from '../theme';

function Lista({ titulo, itens }: { titulo: string; itens: string[] }) {
  return (
    <Cartao>
      <Text style={[s.texto, s.forte]}>{titulo}</Text>
      {itens.map((i) => (
        <Text key={i} style={[s.textoMudo, { marginTop: 6, lineHeight: 20 }]}>
          {'•  '}
          {i}
        </Text>
      ))}
    </Cartao>
  );
}

export default function ExcluirDados() {
  const queryClient = useQueryClient();
  const [excluindo, setExcluindo] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  async function excluir() {
    setErro(null);
    setExcluindo(true);
    try {
      await excluirDadosDoApp(() => api.excluirDados(), limparDadosLocais);
      queryClient.clear();
      router.replace('/login');
    } catch (e) {
      setErro(mensagemDeErro(e));
      setExcluindo(false);
    }
  }

  function confirmar() {
    Alert.alert(
      'Excluir os dados do app?',
      'Todos os aparelhos serão desconectados e o app apagará o que guarda neste celular. Você poderá entrar de novo quando quiser, com o código.',
      [
        { text: 'Cancelar', style: 'cancel' },
        { text: 'Excluir', style: 'destructive', onPress: () => void excluir() },
      ],
    );
  }

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.surface }}>
      <Cabecalho titulo="Excluir dados do app" />
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 12 }}>
        <Text style={[s.textoMudo, { fontSize: 14, lineHeight: 20 }]}>
          Você pode apagar os dados que o app guarda sobre você. Isso não cancela nem altera o seu contrato.
        </Text>
        <Lista
          titulo="O que será apagado"
          itens={[
            'Os aparelhos com acesso à sua conta: todos serão desconectados.',
            'Sua sessão neste celular e o que o app guarda nele (aparelho, contrato escolhido e biometria).',
          ]}
        />
        <Lista
          titulo="O que continua"
          itens={[
            "Seu contrato e suas faturas, normalmente, na Vip's Fibra.",
            'Suas conversas com o atendimento: ficam guardadas como registro de atendimento, como as do WhatsApp. Para pedir a exclusão delas, fale com a Vip\'s Fibra.',
            'Dados fiscais e contratuais, pelo prazo previsto em lei.',
          ]}
        />
        {erro && <Aviso texto={erro} tipo="erro" />}
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Excluir meus dados"
          accessibilityState={{ disabled: excluindo, busy: excluindo }}
          disabled={excluindo}
          onPress={confirmar}
          style={{
            minHeight: 48,
            borderRadius: raio.xl,
            alignItems: 'center',
            justifyContent: 'center',
            backgroundColor: cores.dangerText,
            opacity: excluindo ? 0.6 : 1,
            marginTop: 4,
          }}
        >
          <Text style={{ fontFamily: fontes.textoForte, fontSize: 15, color: '#FFFFFF' }}>{excluindo ? 'Excluindo…' : 'Excluir meus dados'}</Text>
        </Pressable>
        <View style={{ height: 8 }} />
      </ScrollView>
    </SafeAreaView>
  );
}
