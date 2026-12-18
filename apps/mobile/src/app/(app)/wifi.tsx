/**
 * Análise do Wi-Fi (RF-033, faixa 2,4/5 GHz): lê sinal e banda no Android, roda o teste de velocidade e guarda tudo no
 * histórico do contrato com o nome do cômodo. O sinal é o que o celular recebe neste ponto, não a potência do roteador.
 * Em dados móveis a análise não vale (RN-34) e contrato suspenso não testa (P-07).
 */
import { useQueryClient } from '@tanstack/react-query';
import * as Network from 'expo-network';
import { useEffect, useRef, useState } from 'react';
import { Platform, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, mensagemDeErro } from '../../api/client';
import { useContratoAtual, useVelocidades } from '../../api/hooks';
import { Aviso, Botao, Cartao, s } from '../../components/ui';
import { formatarUltimoUso } from '../../lib/format';
import { useSessao } from '../../session/store';
import { cores, fontes, raio } from '../../theme';
import { urlSpeedtest } from '../../velocidade/config';
import { CONFIG_PADRAO, medir, type Progresso, type Resultado, ServidorIndisponivel, TesteCancelado } from '../../velocidade/medir';
import { bloqueioDoContrato, redeMovel } from '../../velocidade/regras';
import { criarTransporte } from '../../velocidade/transporte';
import { analisar, canal, medicoesDoComodo, porComodo } from '../../wifi/analise';
import { type Leitura, lerSinal } from '../../wifi/lerSinal';
import { iniciarAoVivo } from '../../wifi/aoVivo';
import { leitorDoCelular } from '../../wifi/nativo';

type Fase = 'pronto' | 'medindo' | 'fim' | 'erro';
type Medicao = { leitura: Leitura | undefined; velocidade: Resultado };
type Vivo = { lido: boolean; leitura: Leitura | undefined };

const ROTULO_ETAPA = { latencia: 'Medindo latência…', download: 'Medindo download…', upload: 'Medindo upload…' } as const;
const COR_VEREDITO = { excelente: cores.primary, bom: cores.primary, fraco: cores.dangerText, ruim: cores.dangerText } as const;
const mb = (v: number) => v.toFixed(1).replace('.', ',');
const ghz = (v: number) => String(v).replace('.', ',');

export default function Wifi() {
  const cliente = useQueryClient();
  const contrato = useContratoAtual();
  const historico = useVelocidades();
  const rede = Network.useNetworkState();
  const tipoRede = rede.type === undefined ? undefined : Network.NetworkStateType[rede.type];
  const [comodo, setComodo] = useState('');
  const [fase, setFase] = useState<Fase>('pronto');
  const [progresso, setProgresso] = useState<Progresso | null>(null);
  const [medicao, setMedicao] = useState<Medicao | null>(null);
  const [mensagem, setMensagem] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [vivo, setVivo] = useState<Vivo | null>(null); // null = medidor desligado
  const [aberto, setAberto] = useState<string | null>(null); // cômodo com o detalhe aberto
  const pararVivo = useRef<(() => void) | null>(null);
  function desligarVivo() {
    pararVivo.current?.();
    pararVivo.current = null;
    setVivo(null);
  }
  function ligarVivo() {
    setVivo({ lido: false, leitura: undefined });
    pararVivo.current = iniciarAoVivo(leitorDoCelular, (leitura) => setVivo({ lido: true, leitura }));
  }
  useEffect(() => () => pararVivo.current?.(), []);
  const cancelar = useRef<AbortController | null>(null);
  const tipoAtual = useRef(tipoRede);
  const passouPorMovel = useRef(false);
  useEffect(() => {
    tipoAtual.current = tipoRede;
    if (fase === 'medindo' && redeMovel(tipoRede)) passouPorMovel.current = true;
  }, [tipoRede, fase]);
  useEffect(() => () => cancelar.current?.abort(), []);

  const bloqueio =
    urlSpeedtest === null
      ? 'A análise de Wi-Fi não está disponível neste aplicativo.'
      : bloqueioDoContrato(contrato?.situacao) ??
        (rede.isConnected === false
          ? 'Sem conexão com a internet.'
          : tipoRede === undefined
            ? 'Verificando a rede…'
            : redeMovel(tipoRede)
              ? 'Conecte-se ao Wi-Fi para analisar. Em dados móveis a análise não vale para a sua fibra.'
              : null);

  async function analisarWifi() {
    if (urlSpeedtest === null) return;
    desligarVivo(); // o diálogo de permissão e o teste não convivem com a leitura periódica
    const ctrl = new AbortController();
    cancelar.current = ctrl;
    passouPorMovel.current = false;
    setFase('medindo');
    setProgresso(null);
    setMedicao(null);
    setMensagem(null);
    setAviso(null);
    try {
      const leitura = await lerSinal(leitorDoCelular); // antes do teste: a permissão pode abrir um diálogo
      const velocidade = await medir(criarTransporte(urlSpeedtest), CONFIG_PADRAO, setProgresso, ctrl.signal);
      setMedicao({ leitura, velocidade });
      setFase('fim');
      const contratoId = useSessao.getState().contratoId;
      if (!passouPorMovel.current && !redeMovel(tipoAtual.current) && contratoId !== null) {
        try {
          const a = leitura ? analisar(leitura.sinalDbm, leitura.frequenciaMhz) : undefined;
          await api.registrarVelocidade(contratoId, {
            ...velocidade,
            comodo: comodo.trim() || null,
            sinal_dbm: leitura?.sinalDbm ?? null,
            banda_ghz: a?.banda ?? null,
          });
          void cliente.invalidateQueries({ queryKey: ['velocidades'] });
        } catch (e) {
          setAviso(mensagemDeErro(e));
        }
      }
    } catch (e) {
      if (e instanceof TesteCancelado) return setFase('pronto');
      setMensagem(e instanceof ServidorIndisponivel ? 'Servidor de teste indisponível. Tente mais tarde.' : mensagemDeErro(e));
      setFase('erro');
    }
  }

  const analise = medicao?.leitura ? analisar(medicao.leitura.sinalDbm, medicao.leitura.frequenciaMhz) : undefined;
  const comodos = porComodo(historico.data ?? []);

  return (
    <SafeAreaView edges={['top']} style={{ flex: 1, backgroundColor: cores.surface }}>
      <View style={{ paddingHorizontal: 20, paddingVertical: 14 }}>
        <Text accessibilityRole="header" style={{ fontFamily: fontes.titulo, fontSize: 18, color: cores.navy900 }}>
          Análise do Wi-Fi
        </Text>
      </View>
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 12 }} keyboardShouldPersistTaps="handled">
        {bloqueio && <Aviso texto={bloqueio} />}
        {fase === 'erro' && mensagem && <Aviso texto={mensagem} tipo="erro" />}
        {aviso && <Aviso texto={aviso} />}

        {fase === 'medindo' ? (
          <Cartao>
            <Text style={[s.texto, s.forte]}>{progresso ? ROTULO_ETAPA[progresso.etapa] : 'Lendo o sinal…'}</Text>
            {progresso?.mbps !== undefined && (
              <Text style={{ fontFamily: fontes.tituloForte, fontSize: 28, color: cores.navy900 }}>{mb(progresso.mbps)} Mb/s</Text>
            )}
            <Botao titulo="Cancelar" variante="secundario" onPress={() => cancelar.current?.abort()} />
          </Cartao>
        ) : (
          <Cartao>
            {medicao && fase === 'fim' && (
              <>
                {analise && medicao.leitura ? (
                  <>
                    <Text style={{ fontFamily: fontes.tituloForte, fontSize: 22, color: COR_VEREDITO[analise.veredito] }}>
                      Sinal {analise.veredito}
                    </Text>
                    <Text style={s.textoMudo}>
                      {medicao.leitura.sinalDbm} dBm · rede de {ghz(analise.banda)} GHz
                      {canal(medicao.leitura.frequenciaMhz) !== undefined ? ` · canal ${canal(medicao.leitura.frequenciaMhz)}` : ''} · neste
                      ponto da casa
                    </Text>
                    {analise.dicas.map((d) => (
                      <Text key={d} style={s.texto}>{d}</Text>
                    ))}
                  </>
                ) : (
                  <Text style={s.textoMudo}>
                    Não foi possível ler o sinal. No Android, libere a localização e ligue-a no celular; no iPhone só a velocidade é medida.
                  </Text>
                )}
                <Text style={[s.texto, s.forte]}>
                  ↓ {mb(medicao.velocidade.download_mbps)} · ↑ {mb(medicao.velocidade.upload_mbps)} Mb/s · {Math.round(medicao.velocidade.latencia_ms)} ms
                </Text>
              </>
            )}
            <Text style={s.textoMudo}>Onde você está? (opcional, para comparar cômodos). Não use nome de pessoa.</Text>
            <TextInput
              value={comodo}
              onChangeText={setComodo}
              maxLength={40}
              placeholder="Ex.: Sala"
              placeholderTextColor={cores.textMuted}
              accessibilityLabel="Nome do cômodo"
              style={{ minHeight: 44, paddingHorizontal: 14, borderRadius: raio.xl, borderWidth: 1.5, borderColor: cores.inputBorder, fontFamily: fontes.texto, fontSize: 15, color: cores.navy900 }}
            />
            <Text style={s.textoMudo}>
              A análise também faz o teste de velocidade, que usa os dados da sua conexão (de algumas centenas de MB a mais de 1 GB).
            </Text>
            <Botao
              titulo={fase === 'fim' || fase === 'erro' ? 'Analisar de novo' : 'Analisar meu Wi-Fi'}
              desabilitado={bloqueio !== null}
              onPress={() => void analisarWifi()}
            />
          </Cartao>
        )}

        {Platform.OS === 'android' && fase !== 'medindo' && (
          <Cartao>
            <Text style={[s.texto, s.forte]}>Andar pela casa</Text>
            {vivo === null ? (
              <>
                <Text style={s.textoMudo}>Veja o sinal em tempo real e ache o melhor ponto. Não usa seus dados e não guarda nada.</Text>
                <Botao titulo="Ver o sinal ao vivo" variante="secundario" desabilitado={bloqueio !== null} onPress={ligarVivo} />
              </>
            ) : (
              <>
                {!vivo.lido ? (
                  <Text style={s.textoMudo}>Lendo o sinal…</Text>
                ) : vivo.leitura ? (
                  <>
                    <Text
                      accessibilityLiveRegion="polite"
                      style={{ fontFamily: fontes.tituloForte, fontSize: 28, color: COR_VEREDITO[analisar(vivo.leitura.sinalDbm, vivo.leitura.frequenciaMhz).veredito] }}
                    >
                      {vivo.leitura.sinalDbm} dBm
                    </Text>
                    <Text style={s.texto}>
                      Sinal {analisar(vivo.leitura.sinalDbm, vivo.leitura.frequenciaMhz).veredito} · {ghz(analisar(vivo.leitura.sinalDbm, vivo.leitura.frequenciaMhz).banda)} GHz
                      {canal(vivo.leitura.frequenciaMhz) !== undefined ? ` · canal ${canal(vivo.leitura.frequenciaMhz)}` : ''}
                    </Text>
                    <View style={{ height: 8, borderRadius: 4, backgroundColor: cores.inputBorder, overflow: 'hidden' }}>
                      <View
                        style={{
                          height: 8,
                          width: `${Math.max(0, Math.min(100, ((vivo.leitura.sinalDbm + 90) / 40) * 100))}%`,
                          backgroundColor: COR_VEREDITO[analisar(vivo.leitura.sinalDbm, vivo.leitura.frequenciaMhz).veredito],
                        }}
                      />
                    </View>
                  </>
                ) : (
                  <Text style={s.textoMudo}>
                    Não foi possível ler o sinal. Libere a localização, ligue-a no celular e conecte-se ao Wi-Fi.
                  </Text>
                )}
                <Botao titulo="Parar" variante="secundario" onPress={desligarVivo} />
              </>
            )}
          </Cartao>
        )}

        <Text accessibilityRole="header" style={{ fontFamily: fontes.titulo, fontSize: 15, color: cores.navy900, marginTop: 6, marginHorizontal: 4 }}>
          Seus cômodos
        </Text>
        {comodos.length === 0 && <Text style={s.textoMudo}>Nenhum cômodo medido ainda. Dê um nome ao cômodo e analise.</Text>}
        {comodos.map(({ comodo: nome, teste, destaque }) => {
          const abertoAqui = aberto === nome;
          const medicoes = abertoAqui ? medicoesDoComodo(historico.data ?? [], nome) : [];
          const maior = Math.max(1, ...medicoes.map((m) => m.download_mbps));
          return (
            <Cartao key={nome}>
              <Pressable
                accessibilityRole="button"
                accessibilityState={{ expanded: abertoAqui }}
                accessibilityLabel={`${nome}, ${abertoAqui ? 'ocultar' : 'ver'} últimas medições`}
                onPress={() => setAberto(abertoAqui ? null : nome)}
                style={{ gap: 4, minHeight: 44, justifyContent: 'center' }}
              >
                <Text style={[s.texto, s.forte]}>
                  {nome}
                  {destaque === 'melhor' ? ' · melhor' : destaque === 'pior' ? ' · pior' : ''}
                </Text>
                <Text style={s.texto}>
                  ↓ {mb(teste.download_mbps)} Mb/s
                  {teste.sinal_dbm !== null ? ` · ${teste.sinal_dbm} dBm` : ''}
                  {teste.banda_ghz !== null ? ` · ${ghz(teste.banda_ghz)} GHz` : ''}
                </Text>
                <Text style={s.textoMudo}>{formatarUltimoUso(teste.em)}</Text>
              </Pressable>
              {medicoes.map((m) => (
                <View key={m.id} style={{ gap: 2 }}>
                  <Text style={s.textoMudo}>
                    {formatarUltimoUso(m.em)} · ↓ {mb(m.download_mbps)} Mb/s{m.sinal_dbm !== null ? ` · ${m.sinal_dbm} dBm` : ''}
                  </Text>
                  <View style={{ height: 6, borderRadius: 3, width: `${(m.download_mbps / maior) * 100}%`, backgroundColor: cores.primary }} />
                </View>
              ))}
            </Cartao>
          );
        })}
      </ScrollView>
    </SafeAreaView>
  );
}
