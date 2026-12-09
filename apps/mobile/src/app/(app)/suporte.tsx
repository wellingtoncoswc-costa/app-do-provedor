/**
 * Atendimento (RF-050 a RF-053): chat com a IA e com atendentes do AbbyChat, em tempo real.
 * Design 13 (`Chat.dc.html`). Mídia (RF-051) e push (RF-054) ficam para as próximas etapas.
 */
import { useRef, useState } from 'react';
import { ActivityIndicator, FlatList, KeyboardAvoidingView, Platform, Pressable, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { type ItemLista, type MensagemServidor, type Pendente, horaCurta } from '../../chat/mensagens';
import { useChat } from '../../chat/useChat';
import { Icone } from '../../components/Icone';
import { Aviso, s } from '../../components/ui';
import { cores, fontes, raio } from '../../theme';

const ROTULO_AUTOR = { ia: 'Assistente virtual', atendente: 'Atendente' } as const;

function Balao({ autor, texto, hora, rodape, esmaecido, onPress }: {
  autor: 'cliente' | 'ia' | 'atendente';
  texto: string;
  hora?: string;
  rodape?: string;
  esmaecido?: boolean;
  onPress?: () => void;
}) {
  const meu = autor === 'cliente';
  return (
    <View style={{ alignItems: meu ? 'flex-end' : 'flex-start', marginVertical: 3 }}>
      {!meu && <Text style={[s.textoMudo, { fontSize: 11, marginBottom: 2, marginLeft: 4 }]}>{ROTULO_AUTOR[autor as 'ia' | 'atendente']}</Text>}
      <Pressable
        disabled={!onPress}
        onPress={onPress}
        accessibilityRole={onPress ? 'button' : 'text'}
        accessibilityLabel={`${meu ? 'Você' : ROTULO_AUTOR[autor as 'ia' | 'atendente']}: ${texto}`}
        style={{
          maxWidth: '82%',
          paddingHorizontal: 14,
          paddingVertical: 10,
          borderRadius: raio.xl,
          borderBottomRightRadius: meu ? 4 : raio.xl,
          borderBottomLeftRadius: meu ? raio.xl : 4,
          backgroundColor: meu ? cores.primary : cores.surface,
          borderWidth: meu ? 0 : 1,
          borderColor: cores.divider,
          opacity: esmaecido ? 0.6 : 1,
        }}
      >
        <Text style={{ fontFamily: fontes.texto, fontSize: 15, lineHeight: 21, color: meu ? '#FFFFFF' : cores.navy900 }}>{texto}</Text>
      </Pressable>
      {(hora || rodape) && (
        <Text style={[s.textoMudo, { fontSize: 11, marginTop: 2, marginHorizontal: 4, color: rodape ? cores.dangerText : cores.textMuted }]}>
          {rodape ?? hora}
        </Text>
      )}
    </View>
  );
}

function Mensagem({ m }: { m: MensagemServidor }) {
  const semTexto = !m.texto.trim();
  const texto = semTexto && m.anexos.length ? 'Enviei um anexo, que ainda não pode ser exibido no app.' : m.texto;
  return <Balao autor={m.autor} texto={texto} hora={horaCurta(m.criada_em)} />;
}

function PendenteBalao({ p, reenviar }: { p: Pendente; reenviar: (id: string, texto: string) => void }) {
  const falhou = p.estado === 'falhou';
  return (
    <Balao
      autor="cliente"
      texto={p.texto}
      esmaecido={!falhou}
      rodape={falhou ? 'Não enviada · toque para reenviar' : undefined}
      hora={falhou ? undefined : 'Enviando…'}
      onPress={falhou ? () => reenviar(p.clientMsgId, p.texto) : undefined}
    />
  );
}

function Item({ i, reenviar }: { i: ItemLista; reenviar: (id: string, texto: string) => void }) {
  if (i.tipo === 'dia') {
    return (
      <View style={{ alignSelf: 'center', marginVertical: 10, paddingHorizontal: 12, paddingVertical: 4, borderRadius: raio.xl, backgroundColor: cores.divider }}>
        <Text style={[s.textoMudo, { fontSize: 12 }]}>{i.rotulo}</Text>
      </View>
    );
  }
  return i.tipo === 'msg' ? <Mensagem m={i.mensagem} /> : <PendenteBalao p={i.pendente} reenviar={reenviar} />;
}

export default function Suporte() {
  const { itens, conexao, indisponivel, erro, carregado, enviar, reenviar } = useChat();
  const [texto, setTexto] = useState('');
  const lista = useRef<FlatList<ItemLista>>(null);
  const podeEnviar = texto.trim().length > 0;
  const subtitulo = conexao === 'conectado' ? 'Assistente virtual · online' : conexao === 'indisponivel' ? 'Indisponível' : 'Reconectando…';

  function mandar() {
    if (!podeEnviar) return;
    enviar(texto);
    setTexto('');
  }

  return (
    <SafeAreaView edges={['top']} style={{ flex: 1, backgroundColor: cores.navy900 }}>
      <View style={{ paddingHorizontal: 20, paddingVertical: 14 }}>
        <Text accessibilityRole="header" style={{ fontFamily: fontes.titulo, fontSize: 18, color: '#FFFFFF' }}>
          {"Atendimento Vip's Fibra"}
        </Text>
        <Text style={{ fontFamily: fontes.texto, fontSize: 13, color: '#9FB3CC' }}>{subtitulo}</Text>
      </View>
      <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={{ flex: 1, backgroundColor: cores.background }}>
        {indisponivel ? (
          <View style={{ padding: 16 }}>
            <Aviso texto="O atendimento pelo app ainda não está disponível para você. Fale com a Vip's Fibra pelos canais de sempre." />
          </View>
        ) : (
          <>
            {!carregado ? (
              <ActivityIndicator accessibilityLabel="Carregando conversa" color={cores.primary} style={{ marginTop: 32 }} />
            ) : (
              <FlatList
                ref={lista}
                data={itens}
                keyExtractor={(i) => i.chave}
                renderItem={({ item }) => <Item i={item} reenviar={reenviar} />}
                contentContainerStyle={{ padding: 16, flexGrow: 1 }}
                onContentSizeChange={() => lista.current?.scrollToEnd({ animated: true })}
                ListEmptyComponent={
                  <View style={{ flex: 1, justifyContent: 'center', alignItems: 'center', padding: 24 }}>
                    <Text style={[s.texto, s.forte, { textAlign: 'center' }]}>Olá! Como podemos ajudar?</Text>
                    <Text style={[s.textoMudo, { textAlign: 'center', marginTop: 6 }]}>
                      Escreva sua dúvida. O assistente responde na hora e um atendente entra quando for preciso.
                    </Text>
                  </View>
                }
              />
            )}
            {erro && (
              <View style={{ paddingHorizontal: 16 }}>
                <Aviso texto={erro} tipo="erro" />
              </View>
            )}
            <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8, padding: 12, backgroundColor: cores.surface, borderTopWidth: 1, borderTopColor: cores.divider }}>
              <TextInput
                value={texto}
                onChangeText={setTexto}
                placeholder="Mensagem"
                placeholderTextColor={cores.textMuted}
                multiline
                maxLength={2000}
                accessibilityLabel="Escreva sua mensagem"
                style={{ flex: 1, minHeight: 44, maxHeight: 120, paddingHorizontal: 14, paddingVertical: 10, borderRadius: raio.xl, borderWidth: 1.5, borderColor: cores.inputBorder, fontFamily: fontes.texto, fontSize: 15, color: cores.navy900 }}
              />
              <Pressable
                accessibilityRole="button"
                accessibilityLabel="Enviar mensagem"
                accessibilityState={{ disabled: !podeEnviar }}
                disabled={!podeEnviar}
                onPress={mandar}
                style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: podeEnviar ? cores.primary : cores.divider }}
              >
                <Icone nome="seta" cor="#FFFFFF" tamanho={20} />
              </Pressable>
            </View>
          </>
        )}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
