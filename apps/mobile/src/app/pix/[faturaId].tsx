/**
 * Pagamento por Pix (RF-014, RF-015). A confirmação vem do SGP por consulta periódica
 * (não há webhook — docs/08 §2): a cada 10 s por até 10 min (RN-13).
 */
import { useQuery, useQueryClient } from '@tanstack/react-query';
import * as Clipboard from 'expo-clipboard';
import { useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Image, ScrollView, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, mensagemDeErro } from '../../api/client';
import { useFaturas } from '../../api/hooks';
import { Icone } from '../../components/Icone';
import { Aviso, Botao, Cabecalho, Cartao, s } from '../../components/ui';
import { formatarData, formatarMoeda, mesReferencia } from '../../lib/format';
import { useSessao } from '../../session/store';
import { cores, fontes, raio } from '../../theme';

const INTERVALO = 10_000;
const LIMITE = 10 * 60_000;

export default function PagarPix() {
  const { faturaId } = useLocalSearchParams<{ faturaId: string }>();
  const id = Number(faturaId);
  const contratoId = useSessao((e) => e.contratoId) as number;
  const queryClient = useQueryClient();
  const [copiado, setCopiado] = useState(false);
  const [expirou, setExpirou] = useState(false);

  const abertas = useFaturas('abertas');
  const fatura = abertas.data?.find((f) => f.id === id);
  const pix = useQuery({ queryKey: ['pix', contratoId, id], queryFn: () => api.pix(contratoId, id), staleTime: Infinity, retry: 1 });

  const aguardando = copiado && !expirou;
  const pago = abertas.isFetched && !fatura && pix.isSuccess;

  useEffect(() => {
    if (!aguardando || pago) return;
    const t = setInterval(() => queryClient.invalidateQueries({ queryKey: ['faturas', contratoId] }), INTERVALO);
    const fim = setTimeout(() => setExpirou(true), LIMITE);
    return () => {
      clearInterval(t);
      clearTimeout(fim);
    };
  }, [aguardando, pago, contratoId, queryClient]);

  async function copiar() {
    if (!pix.data) return;
    await Clipboard.setStringAsync(pix.data.copia_e_cola);
    setCopiado(true);
  }

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.surface }}>
      <Cabecalho titulo="Pagar com Pix" />
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 14 }}>
        {pago ? (
          <Cartao estilo={{ alignItems: 'center', paddingVertical: 32 }}>
            <Icone nome="ok" cor={cores.successText} tamanho={56} />
            <Text accessibilityLiveRegion="polite" style={{ fontFamily: fontes.titulo, fontSize: 22, color: cores.navy900 }}>Pagamento confirmado</Text>
            <Text style={[s.subtitulo, { textAlign: 'center' }]}>Obrigado! A fatura já aparece como paga.</Text>
          </Cartao>
        ) : (
          <>
            <Cartao estilo={{ alignItems: 'center' }}>
              {fatura && (
                <>
                  <Text style={s.textoMudo}>Fatura de {mesReferencia(fatura.vencimento).toLowerCase()} · vence {formatarData(fatura.vencimento)}</Text>
                  <Text style={{ fontFamily: fontes.tituloForte, fontSize: 32, color: cores.navy900 }}>{formatarMoeda(fatura.valor_atualizado)}</Text>
                </>
              )}
              {pix.isLoading && <ActivityIndicator color={cores.primary} />}
              {pix.isError && <Aviso tipo="erro" texto={mensagemDeErro(pix.error)} />}
              {pix.data?.qrcode_imagem && (
                <Image
                  source={{ uri: pix.data.qrcode_imagem.startsWith('data:') ? pix.data.qrcode_imagem : `data:image/png;base64,${pix.data.qrcode_imagem}` }}
                  accessibilityLabel="QR Code Pix da fatura"
                  style={{ width: 200, height: 200, borderRadius: raio.lg }}
                />
              )}
              {pix.data && (
                <>
                  <Botao
                    titulo={copiado ? 'Código copiado!' : 'Copiar código Pix'}
                    icone={<Icone nome="copiar" cor="#FFFFFF" tamanho={18} />}
                    onPress={copiar}
                    estilo={{ alignSelf: 'stretch' }}
                  />
                  <Text selectable numberOfLines={3} style={[s.textoMudo, { fontSize: 12, backgroundColor: '#F7F9FC', borderRadius: raio.sm, padding: 10, alignSelf: 'stretch' }]}>
                    {pix.data.copia_e_cola}
                  </Text>
                </>
              )}
            </Cartao>
            {aguardando && (
              <View style={{ flexDirection: 'row', gap: 12, alignItems: 'center', backgroundColor: cores.surface, borderRadius: raio.xl, padding: 16 }}>
                <ActivityIndicator color={cores.primary} />
                <Text style={[s.texto, { flex: 1, color: cores.textSecondary, lineHeight: 20 }]}>
                  <Text style={s.forte}>Aguardando pagamento.</Text> Assim que o banco confirmar, avisamos aqui.
                </Text>
              </View>
            )}
            <View style={{ gap: 6, paddingHorizontal: 4 }}>
              {['Copie o código Pix.', 'Abra o app do seu banco e escolha Pix copia e cola.', 'Confira o valor e confirme o pagamento.'].map((t, i) => (
                <Text key={t} style={[s.texto, { color: cores.textSecondary }]}>{i + 1}. {t}</Text>
              ))}
            </View>
          </>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
