import * as Clipboard from 'expo-clipboard';
import Constants from 'expo-constants';
import { router } from 'expo-router';
import { useState } from 'react';
import { Linking, Pressable, ScrollView, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useContratoAtual, useFaturas } from '../../api/hooks';
import type { Fatura } from '../../api/tipos';
import { Icone } from '../../components/Icone';
import { Aviso, Botao, Cartao, Selo, s } from '../../components/ui';
import { formatarData, formatarMoeda, mesReferencia } from '../../lib/format';
import { cores, fontes, raio } from '../../theme';

type Aba = 'abertas' | 'pagas';

const centralUrl = (Constants.expoConfig?.extra as { centralUrl?: string } | undefined)?.centralUrl;

/** Cartão (avulso ou pagamento automático) fica na Central do SGP: o app não recebe nem guarda dados de cartão (RN-14). */
function PagamentoCartao() {
  if (!centralUrl?.startsWith('https://')) return null;
  return (
    <Cartao>
      <Text style={[s.texto, s.forte]}>Cartão e pagamento automático</Text>
      <Text style={s.textoMudo}>
        Pague com cartão ou cadastre um cartão para pagar suas faturas automaticamente. Você entra na Central do Assinante com seu CPF e sua senha da central.
      </Text>
      <Botao titulo="Abrir a Central do Assinante" variante="secundario" onPress={() => Linking.openURL(centralUrl)} />
    </Cartao>
  );
}

function FaturaAberta({ f }: { f: Fatura }) {
  const [copiado, setCopiado] = useState(false);
  return (
    <Cartao>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
        <View style={{ gap: 4 }}>
          <Text style={[s.texto, s.forte]}>{mesReferencia(f.vencimento)}</Text>
          <Text style={s.textoMudo}>Vencimento {formatarData(f.vencimento)}</Text>
        </View>
        <Text style={{ fontFamily: fontes.tituloForte, fontSize: 22, color: cores.navy900 }}>{formatarMoeda(f.valor_atualizado)}</Text>
      </View>
      <Botao
        titulo="Pagar com Pix"
        icone={<Icone nome="pix" cor="#FFFFFF" tamanho={18} />}
        onPress={() => router.push({ pathname: '/pix/[faturaId]', params: { faturaId: String(f.id) } })}
      />
      <View style={{ flexDirection: 'row', gap: 16 }}>
        {f.linha_digitavel && (
          <Pressable
            accessibilityRole="button"
            onPress={async () => { await Clipboard.setStringAsync(f.linha_digitavel ?? ''); setCopiado(true); }}
            style={{ minHeight: 44, justifyContent: 'center' }}
          >
            <Text style={[s.texto, s.forte, { color: cores.primary }]}>{copiado ? 'Linha copiada!' : 'Copiar linha digitável'}</Text>
          </Pressable>
        )}
        {f.pdf_url && (
          <Pressable accessibilityRole="link" onPress={() => Linking.openURL(f.pdf_url ?? '')} style={{ minHeight: 44, justifyContent: 'center' }}>
            <Text style={[s.texto, s.forte, { color: cores.primary }]}>Baixar PDF</Text>
          </Pressable>
        )}
      </View>
    </Cartao>
  );
}

export default function Faturas() {
  const [aba, setAba] = useState<Aba>('abertas');
  const contrato = useContratoAtual();
  const abertas = useFaturas('abertas');
  const pagas = useFaturas('pagas');
  const atual = aba === 'abertas' ? abertas : pagas;

  return (
    <SafeAreaView edges={['top']} style={{ flex: 1, backgroundColor: cores.surface }}>
      <View style={{ paddingHorizontal: 20, paddingTop: 20, borderBottomWidth: 1, borderBottomColor: '#E3E9F1' }}>
        <Text accessibilityRole="header" style={[s.titulo, { fontSize: 24 }]}>Faturas</Text>
        <Text style={s.textoMudo}>Contrato {contrato?.id} · {contrato?.plano}</Text>
        <View accessibilityRole="tablist" style={{ flexDirection: 'row', gap: 24, marginTop: 14 }}>
          {(['abertas', 'pagas'] as const).map((a) => (
            <Pressable
              key={a}
              accessibilityRole="tab"
              accessibilityState={{ selected: aba === a }}
              onPress={() => setAba(a)}
              style={{ paddingVertical: 10, borderBottomWidth: 3, borderBottomColor: aba === a ? cores.primary : 'transparent' }}
            >
              <Text style={{ fontFamily: aba === a ? fontes.textoForte : fontes.textoMedio, fontSize: 15, color: aba === a ? cores.primary : cores.textMuted }}>
                {a === 'abertas' ? `Em aberto${abertas.data ? ` (${abertas.data.length})` : ''}` : 'Pagas'}
              </Text>
            </Pressable>
          ))}
        </View>
      </View>
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 12 }}>
        {atual.isLoading && <Text style={s.textoMudo}>Carregando…</Text>}
        {atual.isError && <Aviso tipo="erro" texto="Não foi possível carregar as faturas. Puxe para atualizar." />}
        {aba === 'abertas' && abertas.data?.length === 0 && (
          <Aviso texto="Você não tem faturas em aberto neste contrato." />
        )}
        {aba === 'abertas' && abertas.data?.map((f) => <FaturaAberta key={f.id} f={f} />)}
        {aba === 'abertas' && <PagamentoCartao />}
        {aba === 'pagas' && (
          <>
            <Text style={{ fontFamily: fontes.titulo, fontSize: 15, color: cores.navy900 }}>Pagas nos últimos 6 meses</Text>
            <View style={{ backgroundColor: cores.surface, borderRadius: raio.xl, paddingHorizontal: 16 }}>
              {pagas.data?.map((f, i) => (
                <View
                  key={f.id}
                  style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 12, borderBottomWidth: i === (pagas.data?.length ?? 0) - 1 ? 0 : 1, borderBottomColor: cores.divider }}
                >
                  <View style={{ flex: 1, gap: 2 }}>
                    <Text style={[s.texto, s.forte]}>{mesReferencia(f.vencimento)}</Text>
                    <Text style={[s.textoMudo, { fontSize: 12 }]}>Pago em {f.pago_em ? formatarData(f.pago_em, false) : '-'}</Text>
                  </View>
                  <Text style={[s.texto, s.forte]}>{formatarMoeda(f.valor)}</Text>
                  <Selo texto="Pago" tipo="sucesso" />
                </View>
              ))}
            </View>
          </>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
