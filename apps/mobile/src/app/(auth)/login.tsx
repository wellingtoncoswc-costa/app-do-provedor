import { router } from 'expo-router';
import { useState } from 'react';
import { Image, KeyboardAvoidingView, Platform, ScrollView, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, mensagemDeErro } from '../../api/client';
import { Aviso, Botao, Campo, s } from '../../components/ui';
import { documentoCompleto, mascararDocumento } from '../../lib/format';
import { marca } from '../../tenant';
import { cores, fontes } from '../../theme';

export default function Login() {
  const [documento, setDocumento] = useState('');
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  async function continuar() {
    setErro(null);
    setCarregando(true);
    try {
      const { desafio, contatos } = await api.iniciar(documento);
      if (contatos.length === 0) {
        setErro(`Não encontramos um contato cadastrado para este documento. Fale com a ${marca.nomeProvedor}.`);
        return;
      }
      router.push({ pathname: '/codigo', params: { desafio, contatos: JSON.stringify(contatos) } });
    } catch (e) {
      setErro(mensagemDeErro(e));
    } finally {
      setCarregando(false);
    }
  }

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.surface }}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <ScrollView contentContainerStyle={{ flexGrow: 1, padding: 24, paddingTop: 48 }} keyboardShouldPersistTaps="handled">
          <Image
            source={marca.logoAzul}
            accessibilityLabel={marca.nomeProvedor}
            style={{ width: 210, height: 142, alignSelf: 'center' }}
            resizeMode="contain"
          />
          <View style={{ marginTop: 40, gap: 8 }}>
            <Text accessibilityRole="header" style={s.titulo}>Acesse sua conta</Text>
            <Text style={s.subtitulo}>Informe o CPF ou CNPJ do titular do contrato.</Text>
          </View>
          <View style={{ marginTop: 28 }}>
            <Campo
              rotulo="CPF ou CNPJ"
              value={documento}
              onChangeText={(t) => setDocumento(mascararDocumento(t))}
              placeholder="000.000.000-00"
              keyboardType="number-pad"
              autoComplete="off"
              returnKeyType="go"
              onSubmitEditing={() => documentoCompleto(documento) && continuar()}
            />
          </View>
          <Botao
            titulo="Continuar"
            onPress={continuar}
            carregando={carregando}
            desabilitado={!documentoCompleto(documento)}
            estilo={{ marginTop: 20 }}
          />
          <View style={{ marginTop: 20 }}>
            {erro ? (
              <Aviso tipo="erro" texto={erro} />
            ) : (
              <Aviso texto="Por segurança, vamos enviar um código para o WhatsApp ou e-mail cadastrado no seu contrato." />
            )}
          </View>
          <View style={{ flexGrow: 1 }} />
          <Text style={[s.textoMudo, { textAlign: 'center', fontFamily: fontes.texto, marginTop: 24 }]}>
            Ainda não é cliente? Fale com a {marca.nomeProvedor}.
          </Text>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
