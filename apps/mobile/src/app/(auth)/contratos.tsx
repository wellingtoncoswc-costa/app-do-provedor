import * as LocalAuthentication from 'expo-local-authentication';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, Switch, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Icone } from '../../components/Icone';
import { Selo, s } from '../../components/ui';
import { biometriaAtiva, definirBiometria, useSessao } from '../../session/store';
import { cores, fontes, raio } from '../../theme';

export default function Contratos() {
  const { nome, contratos, contratoId, escolherContrato } = useSessao();
  const [temBiometria, setTemBiometria] = useState(false);
  const [biometria, setBiometria] = useState(false);

  useEffect(() => {
    (async () => {
      const disponivel = (await LocalAuthentication.hasHardwareAsync()) && (await LocalAuthentication.isEnrolledAsync());
      setTemBiometria(disponivel);
      setBiometria(disponivel && (await biometriaAtiva()));
    })();
  }, []);

  async function alternarBiometria(valor: boolean) {
    if (valor) {
      const r = await LocalAuthentication.authenticateAsync({ promptMessage: 'Confirme para ativar' });
      if (!r.success) return;
    }
    await definirBiometria(valor);
    setBiometria(valor);
  }

  async function escolher(id: number) {
    await escolherContrato(id);
    router.replace('/inicio');
  }

  const primeiroNome = (nome ?? '').split(' ')[0];

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.background }}>
      <ScrollView contentContainerStyle={{ padding: 20, paddingTop: 32, gap: 12 }}>
        <Text style={s.subtitulo}>Olá, {primeiroNome.charAt(0) + primeiroNome.slice(1).toLowerCase()}</Text>
        <Text accessibilityRole="header" style={[s.titulo, { fontSize: 24, lineHeight: 32, marginBottom: 12 }]}>
          Qual contrato você quer acessar?
        </Text>
        {contratos.map((c) => {
          const suspenso = c.situacao === 'suspenso';
          const selecionado = c.id === contratoId;
          return (
            <Pressable
              key={c.id}
              accessibilityRole="button"
              onPress={() => escolher(c.id)}
              style={{
                backgroundColor: cores.surface,
                borderRadius: raio.xl,
                borderWidth: selecionado ? 2 : 1.5,
                borderColor: selecionado ? cores.primary : cores.border,
                padding: 18,
                gap: 10,
              }}
            >
              <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
                <Text style={[s.textoMudo, s.forte]}>Contrato nº {c.id}</Text>
                <Selo texto={suspenso ? 'Suspenso' : 'Ativo'} tipo={suspenso ? 'alerta' : 'sucesso'} />
              </View>
              <Text style={{ fontFamily: fontes.titulo, fontSize: 18, color: cores.navy900 }}>{c.plano}</Text>
              {c.endereco && (
                <View style={{ flexDirection: 'row', gap: 8 }}>
                  <Icone nome="local" cor={cores.textMuted} tamanho={18} />
                  <Text style={[s.texto, { color: cores.textSecondary, flex: 1 }]}>{c.endereco}</Text>
                </View>
              )}
            </Pressable>
          );
        })}

        {temBiometria && (
          <View style={{ marginTop: 8, flexDirection: 'row', alignItems: 'center', gap: 12, backgroundColor: cores.surface, borderRadius: raio.xl, padding: 16 }}>
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={[s.texto, s.forte, { fontSize: 15 }]}>Entrar com biometria</Text>
              <Text style={s.textoMudo}>Na próxima vez, sem código.</Text>
            </View>
            <Switch
              accessibilityLabel="Entrar com biometria"
              value={biometria}
              onValueChange={alternarBiometria}
              trackColor={{ true: cores.brandGreen, false: '#C9D3E1' }}
              thumbColor="#FFFFFF"
            />
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
