/** Anexos no balão (T6b): foto com miniatura, PDF e mensagem de voz. O arquivo vem por rota autenticada, via cache local. */
import { useQueryClient } from '@tanstack/react-query';
import { File } from 'expo-file-system';
import { useAudioPlayer, useAudioPlayerStatus } from 'expo-audio';
import * as Sharing from 'expo-sharing';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Image, Pressable, Text, View } from 'react-native';

import { baixarAnexoLocal, mensagemDeErro } from '../api/client';
import { Icone } from '../components/Icone';
import { s } from '../components/ui';
import { cores, fontes, raio } from '../theme';
import { formatarDuracao, formatarTamanho, rotuloAnexo } from './anexos';
import type { Anexo } from './mensagens';

const chave = (mensagemId: number, a: Anexo) => ['anexo', mensagemId, a.indice] as const;

function useBaixar(mensagemId: number, a: Anexo) {
  const qc = useQueryClient();
  return () => qc.fetchQuery({ queryKey: chave(mensagemId, a), queryFn: () => baixarAnexoLocal(mensagemId, a.indice, a.mime), staleTime: Infinity });
}

async function abrir(uri: string, mime: string | null) {
  try {
    await File.preview(new File(uri));
  } catch {
    if (await Sharing.isAvailableAsync()) await Sharing.shareAsync(uri, { mimeType: mime ?? undefined });
  }
}

function Foto({ mensagemId, a }: { mensagemId: number; a: Anexo }) {
  const baixar = useBaixar(mensagemId, a);
  const [uri, setUri] = useState<string | null>(null);
  const [falhou, setFalhou] = useState(false);
  useEffect(() => {
    let vivo = true;
    baixar().then((u) => vivo && setUri(u), () => vivo && setFalhou(true));
    return () => { vivo = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mensagemId, a.indice]);
  if (falhou) return <Texto t="Não foi possível carregar a foto." />;
  if (!uri) return <ActivityIndicator accessibilityLabel="Carregando foto" color={cores.primary} style={{ width: 220, height: 160 }} />;
  return (
    <Pressable accessibilityRole="imagebutton" accessibilityLabel="Abrir foto" onPress={() => void abrir(uri, a.mime)}>
      <Image source={{ uri }} style={{ width: 220, height: 160, borderRadius: raio.lg }} resizeMode="cover" />
    </Pressable>
  );
}

function Documento({ mensagemId, a }: { mensagemId: number; a: Anexo }) {
  const baixar = useBaixar(mensagemId, a);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  async function tocar() {
    setErro(null);
    setOcupado(true);
    try {
      await abrir(await baixar(), a.mime);
    } catch (e) {
      setErro(mensagemDeErro(e));
    } finally {
      setOcupado(false);
    }
  }
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={`Abrir ${rotuloAnexo(a)}`} onPress={() => void tocar()} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 44 }}>
      {ocupado ? <ActivityIndicator color={cores.primary} /> : <Icone nome="documento" cor={cores.primary} tamanho={26} />}
      <View style={{ flexShrink: 1 }}>
        <Text style={[s.texto, s.forte, { color: cores.navy900 }]} numberOfLines={1}>{rotuloAnexo(a)}</Text>
        <Text style={[s.textoMudo, { fontSize: 12 }]}>{erro ?? (formatarTamanho(a.tamanho_bytes) || 'Toque para abrir')}</Text>
      </View>
    </Pressable>
  );
}

function Reprodutor({ uri }: { uri: string }) {
  const player = useAudioPlayer(uri);
  const status = useAudioPlayerStatus(player);
  useEffect(() => {
    player.play();
  }, [player]);
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={status.playing ? 'Pausar áudio' : 'Tocar áudio'}
      onPress={() => (status.playing ? player.pause() : player.play())}
      style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 44 }}
    >
      <Icone nome={status.playing ? 'ok' : 'seta'} cor={cores.primary} tamanho={26} />
      <Text style={[s.textoMudo, { fontSize: 13 }]}>{formatarDuracao(status.currentTime)} / {formatarDuracao(status.duration)}</Text>
    </Pressable>
  );
}

function Audio({ mensagemId, a }: { mensagemId: number; a: Anexo }) {
  const baixar = useBaixar(mensagemId, a);
  const [uri, setUri] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  async function ouvir() {
    setErro(null);
    setOcupado(true);
    try {
      setUri(await baixar());
    } catch (e) {
      setErro(mensagemDeErro(e));
    } finally {
      setOcupado(false);
    }
  }
  if (uri) return <Reprodutor uri={uri} />;
  return (
    <Pressable accessibilityRole="button" accessibilityLabel="Ouvir mensagem de voz" onPress={() => void ouvir()} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 44 }}>
      {ocupado ? <ActivityIndicator color={cores.primary} /> : <Icone nome="microfone" cor={cores.primary} tamanho={24} />}
      <Text style={[s.texto, s.forte, { color: cores.navy900 }]}>{erro ?? 'Mensagem de voz · toque para ouvir'}</Text>
    </Pressable>
  );
}

function Texto({ t }: { t: string }) {
  return <Text style={{ fontFamily: fontes.texto, fontSize: 13, color: cores.textMuted }}>{t}</Text>;
}

/** Um anexo do histórico. Pix, vídeo, link externo e arquivo ausente aparecem só como aviso, sem baixar nada. */
export function AnexoMensagem({ mensagemId, anexo }: { mensagemId: number; anexo: Anexo }) {
  if (!anexo.disponivel) return <Texto t={`${rotuloAnexo(anexo)}: disponível só com o atendente.`} />;
  if (anexo.tipo === 'image') return <Foto mensagemId={mensagemId} a={anexo} />;
  if (anexo.tipo === 'audio') return <Audio mensagemId={mensagemId} a={anexo} />;
  return <Documento mensagemId={mensagemId} a={anexo} />;
}
