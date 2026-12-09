/**
 * Atendimento (RF-050 a RF-053): chat com a IA e com atendentes do AbbyChat, em tempo real, com foto, PDF e voz.
 * Design 13 (`Chat.dc.html`). Push (RF-054) fica para a próxima etapa.
 */
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { ActivityIndicator, FlatList, Image, KeyboardAvoidingView, Modal, Platform, Pressable, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { AnexoMensagem } from '../../chat/Anexos';
import { type ArquivoLocal, formatarDuracao, rotuloAnexo, validarAnexoLocal } from '../../chat/anexos';
import { type Escolha, escolherFoto, escolherPdf, tirarFoto } from '../../chat/escolher';
import { type ItemLista, type MensagemServidor, type Pendente, horaCurta, textoVisivel } from '../../chat/mensagens';
import { useChat } from '../../chat/useChat';
import { useGravador } from '../../chat/useGravador';
import { Icone, type NomeIcone } from '../../components/Icone';
import { Aviso, s } from '../../components/ui';
import { cores, fontes, raio } from '../../theme';

const ROTULO_AUTOR = { ia: 'Assistente virtual', atendente: 'Atendente' } as const;

function Balao({ autor, texto, extra, hora, rodape, esmaecido, onPress }: {
  autor: 'cliente' | 'ia' | 'atendente';
  texto: string;
  extra?: ReactNode;
  hora?: string;
  rodape?: string;
  esmaecido?: boolean;
  onPress?: () => void;
}) {
  const meu = autor === 'cliente';
  const quem = meu ? 'Você' : ROTULO_AUTOR[autor as 'ia' | 'atendente'];
  return (
    <View style={{ alignItems: meu ? 'flex-end' : 'flex-start', marginVertical: 3 }}>
      {!meu && <Text style={[s.textoMudo, { fontSize: 11, marginBottom: 2, marginLeft: 4 }]}>{quem}</Text>}
      <Pressable
        disabled={!onPress}
        onPress={onPress}
        accessibilityRole={onPress ? 'button' : 'text'}
        accessibilityLabel={`${quem}: ${texto || 'anexo'}`}
        style={{
          maxWidth: '82%',
          gap: 8,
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
        {extra}
        {!!texto && <Text style={{ fontFamily: fontes.texto, fontSize: 15, lineHeight: 21, color: meu ? '#FFFFFF' : cores.navy900 }}>{texto}</Text>}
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
  const extra = m.anexos.length ? (
    <View style={{ gap: 8 }}>
      {m.anexos.map((a) => (
        <AnexoMensagem key={a.indice} mensagemId={m.id} anexo={a} />
      ))}
    </View>
  ) : undefined;
  return <Balao autor={m.autor} texto={textoVisivel(m)} extra={extra} hora={horaCurta(m.criada_em)} />;
}

function PreviaLocal({ a }: { a: ArquivoLocal }) {
  if (a.categoria === 'image') return <Image source={{ uri: a.uri }} style={{ width: 220, height: 160, borderRadius: raio.lg }} resizeMode="cover" />;
  return <Text style={[s.texto, s.forte, { color: '#FFFFFF' }]}>{a.categoria === 'audio' ? `Mensagem de voz${a.duracaoS ? ` · ${formatarDuracao(a.duracaoS)}` : ''}` : rotuloAnexo({ tipo: 'document', nome: a.nome })}</Text>;
}

function PendenteBalao({ p, reenviar }: { p: Pendente; reenviar: (id: string, texto: string, anexo?: ArquivoLocal) => void }) {
  const falhou = p.estado === 'falhou';
  return (
    <Balao
      autor="cliente"
      texto={p.texto}
      extra={p.anexo ? <PreviaLocal a={p.anexo} /> : undefined}
      esmaecido={!falhou}
      rodape={falhou ? 'Não enviada · toque para reenviar' : undefined}
      hora={falhou ? undefined : 'Enviando…'}
      onPress={falhou ? () => reenviar(p.clientMsgId, p.texto, p.anexo) : undefined}
    />
  );
}

function Item({ i, reenviar }: { i: ItemLista; reenviar: (id: string, texto: string, anexo?: ArquivoLocal) => void }) {
  if (i.tipo === 'dia') {
    return (
      <View style={{ alignSelf: 'center', marginVertical: 10, paddingHorizontal: 12, paddingVertical: 4, borderRadius: raio.xl, backgroundColor: cores.divider }}>
        <Text style={[s.textoMudo, { fontSize: 12 }]}>{i.rotulo}</Text>
      </View>
    );
  }
  return i.tipo === 'msg' ? <Mensagem m={i.mensagem} /> : <PendenteBalao p={i.pendente} reenviar={reenviar} />;
}

function FolhaAnexar({ visivel, fechar, escolher }: { visivel: boolean; fechar: () => void; escolher: (f: () => Promise<Escolha>) => void }) {
  const opcoes: { titulo: string; icone: NomeIcone; acao: () => Promise<Escolha> }[] = [
    { titulo: 'Foto da galeria', icone: 'documento', acao: escolherFoto },
    { titulo: 'Tirar foto', icone: 'local', acao: tirarFoto },
    { titulo: 'Documento PDF', icone: 'documento', acao: escolherPdf },
  ];
  return (
    <Modal visible={visivel} transparent animationType="fade" onRequestClose={fechar}>
      <Pressable accessibilityLabel="Fechar" style={{ flex: 1, backgroundColor: 'rgba(6,42,85,0.45)', justifyContent: 'flex-end' }} onPress={fechar}>
        <View style={{ backgroundColor: cores.surface, borderTopLeftRadius: raio.xl, borderTopRightRadius: raio.xl, padding: 16, gap: 4 }}>
          <Text accessibilityRole="header" style={[s.texto, s.forte, { marginBottom: 8 }]}>Anexar</Text>
          {opcoes.map((o) => (
            <Pressable key={o.titulo} accessibilityRole="button" onPress={() => { fechar(); escolher(o.acao); }} style={{ minHeight: 52, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
              <Icone nome={o.icone} cor={cores.primary} tamanho={22} />
              <Text style={[s.texto, { fontSize: 16 }]}>{o.titulo}</Text>
            </Pressable>
          ))}
          <Pressable accessibilityRole="button" onPress={fechar} style={{ minHeight: 52, alignItems: 'center', justifyContent: 'center' }}>
            <Text style={[s.texto, s.forte, { color: cores.textMuted }]}>Cancelar</Text>
          </Pressable>
        </View>
      </Pressable>
    </Modal>
  );
}

const BOTAO = { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' } as const;

export default function Suporte() {
  const { itens, conexao, indisponivel, erro, carregado, enviar, enviarAnexo, reenviar, avisar } = useChat();
  const [texto, setTexto] = useState('');
  const [folha, setFolha] = useState(false);
  const lista = useRef<FlatList<ItemLista>>(null);
  const limite = useRef<() => void>(() => undefined);
  const gravador = useGravador(() => limite.current());
  const podeEnviar = texto.trim().length > 0;
  const subtitulo = conexao === 'conectado' ? 'Assistente virtual · online' : conexao === 'indisponivel' ? 'Indisponível' : 'Reconectando…';

  function mandar() {
    if (!podeEnviar) return;
    enviar(texto);
    setTexto('');
  }

  async function anexar(buscar: () => Promise<Escolha>) {
    try {
      const r = await buscar();
      if (!r) return; // cancelou
      if (!r.ok) return avisar(r.mensagem);
      avisar(null);
      enviarAnexo(r.arquivo, texto); // o texto digitado vira a legenda
      setTexto('');
    } catch {
      avisar('Não foi possível abrir o arquivo. Tente de novo.');
    }
  }

  async function gravar() {
    try {
      await gravador.iniciar();
    } catch {
      avisar('Não foi possível começar a gravação. Tente de novo.');
    }
  }

  async function enviarGravacao() {
    try {
      const a = await gravador.parar();
      if (!a) return avisar('A gravação não gerou áudio. Tente de novo.');
      const v = validarAnexoLocal({ mime: a.mime, duracaoS: a.duracaoS });
      if (!v.ok) return avisar(v.mensagem);
      avisar(null);
      enviarAnexo(a, '');
    } catch {
      avisar('Não foi possível enviar o áudio. Tente de novo.');
    }
  }

  useEffect(() => {
    limite.current = () => void enviarGravacao(); // no limite de 3 min, o áudio é enviado sozinho
  });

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
                      Escreva sua dúvida, envie uma foto ou PDF, ou grave um áudio. O assistente responde na hora e um atendente entra quando for preciso.
                    </Text>
                  </View>
                }
              />
            )}
            {(erro || gravador.erro) && (
              <View style={{ paddingHorizontal: 16 }}>
                <Aviso texto={(erro ?? gravador.erro) as string} tipo="erro" />
              </View>
            )}
            {gravador.gravando ? (
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, padding: 12, backgroundColor: cores.surface, borderTopWidth: 1, borderTopColor: cores.divider }}>
                <View style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: cores.dangerText }} />
                <Text accessibilityLiveRegion="polite" style={[s.texto, s.forte, { flex: 1 }]}>Gravando {formatarDuracao(gravador.segundos)} / 3:00</Text>
                <Pressable accessibilityRole="button" accessibilityLabel="Cancelar gravação" onPress={() => void gravador.cancelar()} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: 8 }}>
                  <Text style={[s.texto, s.forte, { color: cores.textMuted }]}>Cancelar</Text>
                </Pressable>
                <Pressable accessibilityRole="button" accessibilityLabel="Enviar áudio" onPress={() => void enviarGravacao()} style={[BOTAO, { backgroundColor: cores.primary }]}>
                  <Icone nome="seta" cor="#FFFFFF" tamanho={20} />
                </Pressable>
              </View>
            ) : (
              <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8, padding: 12, backgroundColor: cores.surface, borderTopWidth: 1, borderTopColor: cores.divider }}>
                <Pressable accessibilityRole="button" accessibilityLabel="Anexar foto ou documento" onPress={() => setFolha(true)} style={BOTAO}>
                  <Icone nome="clipe" cor={cores.primary} tamanho={24} />
                </Pressable>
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
                {podeEnviar ? (
                  <Pressable accessibilityRole="button" accessibilityLabel="Enviar mensagem" onPress={mandar} style={[BOTAO, { backgroundColor: cores.primary }]}>
                    <Icone nome="seta" cor="#FFFFFF" tamanho={20} />
                  </Pressable>
                ) : (
                  <Pressable accessibilityRole="button" accessibilityLabel="Gravar áudio" onPress={() => void gravar()} style={[BOTAO, { backgroundColor: cores.primary }]}>
                    <Icone nome="microfone" cor="#FFFFFF" tamanho={22} />
                  </Pressable>
                )}
              </View>
            )}
            <FolhaAnexar visivel={folha} fechar={() => setFolha(false)} escolher={(f) => void anexar(f)} />
          </>
        )}
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
