import { router } from 'expo-router';
import { Image, Pressable, RefreshControl, ScrollView, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { useCentral, useConexao, useContratoAtual, useFaturas } from '../../api/hooks';
import { Icone, type NomeIcone } from '../../components/Icone';
import { Botao, Cartao, Selo, s } from '../../components/ui';
import { formatarData, formatarMoeda, mesReferencia } from '../../lib/format';
import { useSessao } from '../../session/store';
import { marca } from '../../tenant';
import { cores, fontes, raio } from '../../theme';

const ATALHOS: { titulo: string; icone: NomeIcone; destino: '/wifi' | '/faturas' | '/suporte' | '/documentos' }[] = [
  { titulo: 'Meu Wi-Fi', icone: 'wifi', destino: '/wifi' },
  { titulo: '2ª via', icone: 'faturas', destino: '/faturas' },
  { titulo: 'Documentos', icone: 'documento', destino: '/documentos' },
  { titulo: 'Atendimento', icone: 'suporte', destino: '/suporte' },
];

export default function Inicio() {
  const nome = useSessao((e) => e.nome) ?? '';
  const contrato = useContratoAtual();
  const abertas = useFaturas('abertas');
  const conexao = useConexao();
  const naoLidas = useCentral().data?.nao_lidas ?? 0;
  const suspenso = contrato?.situacao === 'suspenso';
  const proxima = abertas.data?.[0];
  const vencida = proxima ? proxima.vencimento < new Date().toISOString().slice(0, 10) : false;

  return (
    <SafeAreaView edges={['top']} style={{ flex: 1, backgroundColor: cores.navy900 }}>
      <ScrollView
        style={{ backgroundColor: cores.background }}
        refreshControl={
          <RefreshControl
            refreshing={abertas.isRefetching}
            onRefresh={() => { abertas.refetch(); conexao.refetch(); }}
            tintColor="#FFFFFF"
          />
        }
      >
        <View style={{ backgroundColor: cores.navy900, padding: 20, paddingBottom: suspenso ? 20 : 64, gap: 16 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <Image source={marca.simbolo} style={{ width: 40, height: 40 }} accessibilityIgnoresInvertColors />
            <View style={{ flex: 1 }}>
              <Text style={{ fontFamily: fontes.texto, fontSize: 13, color: '#B9C8DD' }}>Olá,</Text>
              <Text style={{ fontFamily: fontes.titulo, fontSize: 18, color: '#FFFFFF' }}>{nome}</Text>
            </View>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={naoLidas > 0 ? `Notificações, ${naoLidas} não lidas` : 'Notificações'}
              onPress={() => router.push('/notificacoes')}
              style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}
            >
              <Icone nome="sino" cor="#FFFFFF" />
              {naoLidas > 0 && (
                <View style={{ position: 'absolute', top: 4, right: 2, minWidth: 18, height: 18, borderRadius: 9, paddingHorizontal: 4, backgroundColor: cores.brandGreen, alignItems: 'center', justifyContent: 'center' }}>
                  <Text style={{ fontFamily: fontes.textoForte, fontSize: 11, color: cores.navy900 }}>{naoLidas > 9 ? '9+' : naoLidas}</Text>
                </View>
              )}
            </Pressable>
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Trocar de contrato"
            onPress={() => router.push('/contratos')}
            style={{ alignSelf: 'flex-start', minHeight: 36, flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: cores.navy800, borderRadius: raio.pill, paddingHorizontal: 14 }}
          >
            <Text style={{ fontFamily: fontes.textoMedio, fontSize: 13, color: '#FFFFFF' }}>
              Contrato {contrato?.id} · {contrato?.plano}
            </Text>
            <Icone nome="abaixo" cor="#FFFFFF" tamanho={16} />
          </Pressable>
        </View>

        <Cartao estilo={{ marginHorizontal: 16, marginTop: suspenso ? 16 : -48, ...(suspenso && { borderWidth: 1.5, borderColor: '#F2B8A0' }) }}>
          {suspenso ? (
            <View style={{ flexDirection: 'row', gap: 12 }}>
              <Icone nome="alerta" cor={cores.suspendedText} />
              <View style={{ flex: 1, gap: 4 }}>
                <Text style={[s.texto, s.forte, { fontSize: 16, color: cores.suspendedText }]}>Conexão suspensa</Text>
                <Text style={[s.texto, { color: cores.textSecondary, lineHeight: 20 }]}>
                  Há uma fatura em atraso. Pague agora e a conexão volta automaticamente após a confirmação.
                </Text>
              </View>
            </View>
          ) : (
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
                <View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: conexao.data?.online ? cores.brandGreen : cores.dangerText }} />
                <Text style={[s.texto, s.forte, { color: conexao.data?.online ? cores.successText : cores.dangerText }]}>
                  {conexao.isLoading ? 'Verificando conexão…' : conexao.data?.online ? 'Conexão online' : 'Conexão offline'}
                </Text>
              </View>
            </View>
          )}
          <View style={{ height: 1, backgroundColor: '#E8EDF4' }} />
          {abertas.isLoading ? (
            <Text style={s.textoMudo}>Carregando faturas…</Text>
          ) : proxima ? (
            <>
              <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-end' }}>
                <View style={{ gap: 4 }}>
                  <Text style={s.textoMudo}>
                    {mesReferencia(proxima.vencimento)} · {vencida ? 'venceu' : 'vence'} {formatarData(proxima.vencimento, false)}
                  </Text>
                  <Text style={{ fontFamily: fontes.tituloForte, fontSize: 28, color: cores.navy900 }}>
                    {formatarMoeda(proxima.valor_atualizado)}
                  </Text>
                </View>
                <Selo texto={vencida ? 'Vencida' : 'Em aberto'} tipo={vencida ? 'alerta' : 'info'} />
              </View>
              <View style={{ flexDirection: 'row', gap: 10 }}>
                <Botao
                  titulo="Pagar com Pix"
                  icone={<Icone nome="pix" cor="#FFFFFF" tamanho={18} />}
                  onPress={() => router.push({ pathname: '/pix/[faturaId]', params: { faturaId: String(proxima.id) } })}
                  estilo={{ flex: 1, height: 48 }}
                />
                <Botao titulo="Ver faturas" variante="secundario" onPress={() => router.push('/faturas')} estilo={{ flex: 1, height: 48 }} />
              </View>
            </>
          ) : (
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <Icone nome="ok" cor={cores.successText} />
              <Text style={[s.texto, s.forte, { color: cores.successText }]}>Nenhuma fatura em aberto</Text>
            </View>
          )}
        </Cartao>

        <Text style={{ fontFamily: fontes.titulo, fontSize: 16, color: cores.navy900, marginHorizontal: 20, marginTop: 20, marginBottom: 10 }}>Atalhos</Text>
        <View style={{ flexDirection: 'row', gap: 10, marginHorizontal: 16, marginBottom: 10 }}>
          {ATALHOS.map((a) => (
            <Pressable
              key={a.titulo}
              accessibilityRole="button"
              onPress={() => router.push(a.destino)}
              style={{ flex: 1, height: 88, backgroundColor: cores.surface, borderRadius: raio.lg, alignItems: 'center', justifyContent: 'center', gap: 8 }}
            >
              <Icone nome={a.icone} cor={cores.primary} tamanho={26} />
              <Text numberOfLines={1} adjustsFontSizeToFit style={[s.texto, { fontSize: 13, fontFamily: fontes.textoMedio }]}>{a.titulo}</Text>
            </Pressable>
          ))}
        </View>
        <Pressable
          accessibilityRole="button"
          onPress={() => router.push('/velocidade')}
          style={{ marginHorizontal: 16, marginBottom: 24, minHeight: 64, backgroundColor: cores.surface, borderRadius: raio.lg, flexDirection: 'row', alignItems: 'center', gap: 12, paddingHorizontal: 16 }}
        >
          <Icone nome="velocidade" cor={cores.primary} tamanho={26} />
          <View style={{ flex: 1 }}>
            <Text style={[s.texto, s.forte, { fontSize: 15 }]}>Teste de velocidade</Text>
            <Text style={s.textoMudo}>Meça sua conexão e veja o histórico</Text>
          </View>
          <Icone nome="seta" cor={cores.textMuted} tamanho={18} />
        </Pressable>
      </ScrollView>
    </SafeAreaView>
  );
}
