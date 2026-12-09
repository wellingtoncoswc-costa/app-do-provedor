import { router } from 'expo-router';
import type { ReactNode } from 'react';
import {
  ActivityIndicator,
  Pressable,
  StyleSheet,
  Text,
  TextInput,
  type TextInputProps,
  View,
  type ViewStyle,
} from 'react-native';

import { cores, fontes, raio, sombraCartao, tamanho } from '../theme';
import { Icone } from './Icone';

type BotaoProps = {
  titulo: string;
  onPress: () => void;
  variante?: 'primario' | 'secundario';
  carregando?: boolean;
  desabilitado?: boolean;
  icone?: ReactNode;
  estilo?: ViewStyle;
};

export function Botao({ titulo, onPress, variante = 'primario', carregando, desabilitado, icone, estilo }: BotaoProps) {
  const primario = variante === 'primario';
  const inativo = desabilitado || carregando;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!inativo, busy: !!carregando }}
      onPress={onPress}
      disabled={inativo}
      style={({ pressed }) => [
        s.botao,
        primario ? s.botaoPrimario : s.botaoSecundario,
        inativo && { opacity: 0.55 },
        pressed && { opacity: 0.85 },
        estilo,
      ]}
    >
      {carregando ? (
        <ActivityIndicator color={primario ? '#FFFFFF' : cores.primary} />
      ) : (
        <>
          {icone}
          <Text style={[s.botaoTexto, { color: primario ? '#FFFFFF' : cores.primary }]}>{titulo}</Text>
        </>
      )}
    </Pressable>
  );
}

export function Campo({ rotulo, ...props }: TextInputProps & { rotulo: string }) {
  return (
    <View style={{ gap: 8 }}>
      <Text style={s.rotulo}>{rotulo}</Text>
      <TextInput
        accessibilityLabel={rotulo}
        placeholderTextColor="#8A99AD"
        style={s.campo}
        {...props}
      />
    </View>
  );
}

export function Cartao({ children, estilo }: { children: ReactNode; estilo?: ViewStyle }) {
  return <View style={[s.cartao, estilo]}>{children}</View>;
}

const SELOS = {
  sucesso: { fundo: cores.successSoft, texto: cores.successText },
  info: { fundo: cores.primarySoft, texto: cores.primary },
  alerta: { fundo: cores.suspendedSoft, texto: cores.suspendedText },
} as const;

export function Selo({ texto, tipo }: { texto: string; tipo: keyof typeof SELOS }) {
  return (
    <View style={[s.selo, { backgroundColor: SELOS[tipo].fundo }]}>
      <Text style={[s.seloTexto, { color: SELOS[tipo].texto }]}>{texto}</Text>
    </View>
  );
}

export function Cabecalho({ titulo, escuro }: { titulo: string; escuro?: boolean }) {
  const cor = escuro ? '#FFFFFF' : cores.navy900;
  return (
    <View style={[s.cabecalho, escuro ? { backgroundColor: cores.navy900 } : s.cabecalhoClaro]}>
      <Pressable accessibilityRole="button" accessibilityLabel="Voltar" onPress={() => router.back()} style={s.voltar}>
        <Icone nome="voltar" cor={cor} />
      </Pressable>
      <Text accessibilityRole="header" style={[s.cabecalhoTitulo, { color: cor }]}>{titulo}</Text>
    </View>
  );
}

export function Aviso({ texto, tipo = 'info' }: { texto: string; tipo?: 'info' | 'erro' }) {
  const erro = tipo === 'erro';
  return (
    <View
      accessibilityLiveRegion="polite"
      style={[s.aviso, { backgroundColor: erro ? '#FEECEB' : cores.primarySoft }]}
    >
      <Icone nome={erro ? 'alerta' : 'cadeado'} cor={erro ? cores.dangerText : cores.primary} tamanho={20} />
      <Text style={[s.avisoTexto, erro && { color: cores.dangerText }]}>{texto}</Text>
    </View>
  );
}

export const s = StyleSheet.create({
  botao: {
    height: tamanho.buttonHeight,
    borderRadius: raio.lg,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    paddingHorizontal: 16,
  },
  botaoPrimario: { backgroundColor: cores.primary },
  botaoSecundario: { backgroundColor: cores.surface, borderWidth: 1.5, borderColor: cores.inputBorder },
  botaoTexto: { fontFamily: fontes.textoForte, fontSize: 16 },
  rotulo: { fontFamily: fontes.textoForte, fontSize: 14, color: cores.text },
  campo: {
    height: tamanho.inputHeight,
    borderWidth: 1.5,
    borderColor: cores.inputBorder,
    borderRadius: raio.md,
    paddingHorizontal: 16,
    fontSize: 17,
    fontFamily: fontes.texto,
    color: cores.text,
    backgroundColor: '#F7F9FC',
  },
  cartao: { backgroundColor: cores.surface, borderRadius: raio.xxl, padding: 18, gap: 14, ...sombraCartao },
  selo: { borderRadius: raio.pill, paddingHorizontal: 10, paddingVertical: 4, alignSelf: 'flex-start' },
  seloTexto: { fontFamily: fontes.textoForte, fontSize: 12 },
  cabecalho: { height: 64, flexDirection: 'row', alignItems: 'center', gap: 8, paddingHorizontal: 10 },
  cabecalhoClaro: { backgroundColor: cores.surface, borderBottomWidth: 1, borderBottomColor: '#E3E9F1' },
  cabecalhoTitulo: { fontFamily: fontes.titulo, fontSize: 18 },
  voltar: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
  aviso: { flexDirection: 'row', gap: 12, borderRadius: raio.md, padding: 14, alignItems: 'flex-start' },
  avisoTexto: { flex: 1, fontFamily: fontes.texto, fontSize: 13, lineHeight: 19, color: cores.textSecondary },
  titulo: { fontFamily: fontes.titulo, fontSize: 26, lineHeight: 34, color: cores.navy900 },
  subtitulo: { fontFamily: fontes.texto, fontSize: 15, lineHeight: 22, color: cores.textMuted },
  texto: { fontFamily: fontes.texto, fontSize: 14, color: cores.text },
  textoMudo: { fontFamily: fontes.texto, fontSize: 13, color: cores.textMuted },
  forte: { fontFamily: fontes.textoForte },
});
