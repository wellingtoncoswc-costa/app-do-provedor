import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { Pressable, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, mensagemDeErro } from '../../api/client';
import type { ContatoOpcao } from '../../api/tipos';
import { Icone } from '../../components/Icone';
import { Aviso, Botao, s } from '../../components/ui';
import { useSessao } from '../../session/store';
import { cores, fontes, raio } from '../../theme';

const ESPERA_REENVIO = 60;

export default function Codigo() {
  const params = useLocalSearchParams<{ desafio: string; contatos: string }>();
  const contatos: ContatoOpcao[] = JSON.parse(params.contatos ?? '[]');
  const [contatoAtual, setContatoAtual] = useState(0);
  const [codigo, setCodigo] = useState('');
  const [segundos, setSegundos] = useState(ESPERA_REENVIO);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const entrada = useRef<React.ComponentRef<typeof TextInput>>(null);

  async function enviar(id: number) {
    setErro(null);
    try {
      await api.enviarCodigo(params.desafio, id);
      setContatoAtual(id);
      setSegundos(ESPERA_REENVIO);
    } catch (e) {
      setErro(mensagemDeErro(e));
    }
  }

  useEffect(() => {
    // Primeiro envio automático para o contato principal.
    api.enviarCodigo(params.desafio, 0).catch((e: unknown) => setErro(mensagemDeErro(e)));
  }, [params.desafio]);

  useEffect(() => {
    if (segundos <= 0) return;
    const t = setTimeout(() => setSegundos((v) => v - 1), 1000);
    return () => clearTimeout(t);
  }, [segundos]);

  async function entrar() {
    setErro(null);
    setCarregando(true);
    try {
      const sessao = await api.verificar(params.desafio, codigo);
      await useSessao.getState().iniciarSessao(sessao);
      router.replace('/contratos');
    } catch (e) {
      setErro(mensagemDeErro(e));
      setCodigo('');
    } finally {
      setCarregando(false);
    }
  }

  const contato = contatos[contatoAtual];
  const canal = contato?.tipo === 'email' ? 'e-mail' : 'WhatsApp';

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.surface }}>
      <View style={{ flex: 1, padding: 24, paddingTop: 8 }}>
        <Pressable accessibilityRole="button" accessibilityLabel="Voltar" onPress={() => router.back()} style={{ width: 44, height: 44, justifyContent: 'center', marginLeft: -10 }}>
          <Icone nome="voltar" cor={cores.navy900} />
        </Pressable>
        <View style={{ marginTop: 20, gap: 8 }}>
          <Text accessibilityRole="header" style={s.titulo}>Digite o código</Text>
          <Text style={s.subtitulo}>
            Enviamos um código de 6 dígitos para o {canal} <Text style={{ fontFamily: fontes.textoForte, color: cores.text }}>{contato?.mascarado}</Text>.
          </Text>
        </View>

        <Pressable onPress={() => entrada.current?.focus()} accessibilityLabel="Campo do código" style={{ marginTop: 28, flexDirection: 'row', gap: 10 }}>
          {Array.from({ length: 6 }).map((_, i) => {
            const ativo = i === codigo.length;
            return (
              <View
                key={i}
                style={{
                  flex: 1,
                  height: 58,
                  borderRadius: raio.md,
                  borderWidth: ativo ? 2 : 1.5,
                  borderColor: ativo ? cores.brandGreen : codigo[i] ? cores.primary : cores.inputBorder,
                  alignItems: 'center',
                  justifyContent: 'center',
                  backgroundColor: codigo[i] ? cores.surface : '#F7F9FC',
                }}
              >
                <Text style={{ fontFamily: fontes.textoForte, fontSize: 24, color: cores.navy900 }}>{codigo[i] ?? ''}</Text>
              </View>
            );
          })}
        </Pressable>
        <TextInput
          ref={entrada}
          value={codigo}
          onChangeText={(t) => setCodigo(t.replace(/\D/g, '').slice(0, 6))}
          keyboardType="number-pad"
          textContentType="oneTimeCode"
          autoComplete="sms-otp"
          autoFocus
          maxLength={6}
          accessibilityLabel="Código de 6 dígitos"
          style={{ position: 'absolute', opacity: 0, height: 1, width: 1 }}
        />

        <Text style={[s.textoMudo, { marginTop: 16, fontSize: 14 }]}>
          {segundos > 0 ? `Reenviar código em 00:${String(segundos).padStart(2, '0')}` : 'Não recebeu? Escolha outro contato abaixo.'}
        </Text>

        {segundos === 0 && (
          <View style={{ marginTop: 16, gap: 10 }}>
            {contatos.map((c) => (
              <Botao
                key={c.id}
                variante="secundario"
                titulo={`Enviar por ${c.tipo === 'email' ? 'e-mail' : 'WhatsApp'} para ${c.mascarado}`}
                onPress={() => enviar(c.id)}
              />
            ))}
          </View>
        )}

        {erro && <View style={{ marginTop: 16 }}><Aviso tipo="erro" texto={erro} /></View>}
        <View style={{ flexGrow: 1 }} />
        <Botao titulo="Entrar" onPress={entrar} carregando={carregando} desabilitado={codigo.length !== 6} />
      </View>
    </SafeAreaView>
  );
}
