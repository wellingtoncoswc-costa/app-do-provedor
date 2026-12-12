import * as SecureStore from 'expo-secure-store';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, Switch, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useAparelhos } from '../../api/hooks';
import { Icone } from '../../components/Icone';
import { s } from '../../components/ui';
import { ativarBiometria, biometriaAtiva, desativarBiometria, useSessao } from '../../session/store';
import { cores, fontes, raio } from '../../theme';

function Linha({ titulo, detalhe, onPress, ultima }: { titulo: string; detalhe?: string; onPress: () => void; ultima?: boolean }) {
  return (
    <Pressable
      accessibilityRole="button"
      onPress={onPress}
      style={{ minHeight: 52, flexDirection: 'row', alignItems: 'center', gap: 12, borderBottomWidth: ultima ? 0 : 1, borderBottomColor: cores.divider }}
    >
      <Text style={[s.texto, { fontSize: 15, flex: 1 }]}>{titulo}</Text>
      {detalhe && <Text style={s.textoMudo}>{detalhe}</Text>}
      <Icone nome="seta" cor={cores.textMuted} tamanho={18} />
    </Pressable>
  );
}

export default function Conta() {
  const { nome, contratos, sair } = useSessao();
  const aparelhos = useAparelhos();
  const [temBiometria] = useState(() => SecureStore.canUseBiometricAuthentication());
  const [biometria, setBiometria] = useState(false);
  useEffect(() => {
    void biometriaAtiva().then(setBiometria);
  }, []);

  async function alternarBiometria(valor: boolean) {
    if (valor ? await ativarBiometria() : (await desativarBiometria(), true)) setBiometria(valor);
  }
  const iniciais = (nome ?? '').split(' ').filter(Boolean).slice(0, 2).map((p) => p[0]).join('');

  return (
    <SafeAreaView edges={['top']} style={{ flex: 1, backgroundColor: cores.navy900 }}>
      <View style={{ padding: 20, flexDirection: 'row', alignItems: 'center', gap: 14 }}>
        <View style={{ width: 56, height: 56, borderRadius: 28, backgroundColor: cores.brandGreen, alignItems: 'center', justifyContent: 'center' }}>
          <Text style={{ fontFamily: fontes.tituloForte, fontSize: 22, color: cores.navy900 }}>{iniciais}</Text>
        </View>
        <Text style={{ fontFamily: fontes.titulo, fontSize: 18, color: '#FFFFFF', flex: 1 }}>{nome}</Text>
      </View>
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 10 }}>
        <Text style={[s.textoMudo, s.forte, { fontSize: 12, paddingHorizontal: 4 }]}>CONTRATO</Text>
        <View style={{ backgroundColor: cores.surface, borderRadius: raio.xl, paddingHorizontal: 16 }}>
          <Linha titulo="Trocar de contrato" detalhe={`${contratos.length} contrato${contratos.length > 1 ? 's' : ''}`} onPress={() => router.push('/contratos')} ultima />
        </View>
        <Text style={[s.textoMudo, s.forte, { fontSize: 12, paddingHorizontal: 4, marginTop: 6 }]}>SEGURANÇA</Text>
        <View style={{ backgroundColor: cores.surface, borderRadius: raio.xl, paddingHorizontal: 16 }}>
          <Linha
            titulo="Aparelhos com acesso à conta"
            detalhe={aparelhos.data ? String(aparelhos.data.length) : undefined}
            onPress={() => router.push('/aparelhos')}
            ultima
          />
        </View>
        {temBiometria && (
          <>
            <Text style={[s.textoMudo, s.forte, { fontSize: 12, paddingHorizontal: 4, marginTop: 6 }]}>SEGURANÇA</Text>
            <View style={{ backgroundColor: cores.surface, borderRadius: raio.xl, paddingHorizontal: 16, minHeight: 56, flexDirection: 'row', alignItems: 'center' }}>
              <Text style={[s.texto, { fontSize: 15, flex: 1 }]}>Entrar com biometria</Text>
              <Switch accessibilityLabel="Entrar com biometria" value={biometria} onValueChange={(v) => void alternarBiometria(v)} />
            </View>
          </>
        )}
        <Text style={[s.textoMudo, s.forte, { fontSize: 12, paddingHorizontal: 4, marginTop: 6 }]}>NOTIFICAÇÕES</Text>
        <View style={{ backgroundColor: cores.surface, borderRadius: raio.xl, paddingHorizontal: 16 }}>
          <Linha titulo="Preferências de notificação" onPress={() => router.push('/preferencias-notificacoes')} ultima />
        </View>
        <Text style={[s.textoMudo, s.forte, { fontSize: 12, paddingHorizontal: 4, marginTop: 6 }]}>PRIVACIDADE</Text>
        <View style={{ backgroundColor: cores.surface, borderRadius: raio.xl, paddingHorizontal: 16 }}>
          <Linha titulo="Excluir dados do app" onPress={() => router.push('/excluir-dados')} ultima />
        </View>
        <Pressable
          accessibilityRole="button"
          onPress={async () => { await sair(); router.replace('/login'); }}
          style={{ marginTop: 8, minHeight: 48, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8 }}
        >
          <Text style={[s.texto, s.forte, { color: cores.dangerText, fontSize: 15 }]}>Sair</Text>
        </Pressable>
      </ScrollView>
    </SafeAreaView>
  );
}
