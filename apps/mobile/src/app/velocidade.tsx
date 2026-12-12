/**
 * Teste de velocidade (RF-031, RF-033, RF-034): mede latência, jitter, download e upload contra o servidor de teste
 * do provedor (RN-32). Em dados móveis o resultado não vale para a fibra e não vai ao histórico (RN-34); contrato
 * suspenso não testa (P-07). Resultados são do app: servem de diagnóstico.
 */
import { useQueryClient } from '@tanstack/react-query';
import * as Network from 'expo-network';
import { useEffect, useRef, useState } from 'react';
import { Alert, ScrollView, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { api, mensagemDeErro } from '../api/client';
import { useContratoAtual, useVelocidades } from '../api/hooks';
import { Aviso, Botao, Cabecalho, Cartao, s } from '../components/ui';
import { formatarUltimoUso } from '../lib/format';
import { useSessao } from '../session/store';
import { cores, fontes } from '../theme';
import { urlSpeedtest } from '../velocidade/config';
import { CONFIG_PADRAO, medir, type Progresso, type Resultado, ServidorIndisponivel, TesteCancelado } from '../velocidade/medir';
import { bloqueioDoContrato, deveEnviarAoHistorico, redeMovel } from '../velocidade/regras';
import { criarTransporte } from '../velocidade/transporte';

type Fase = 'pronto' | 'medindo' | 'fim' | 'erro';

const ROTULO_ETAPA = { latencia: 'Medindo latência…', download: 'Medindo download…', upload: 'Medindo upload…' } as const;
const mb = (v: number) => v.toFixed(1).replace('.', ',');

function Numero({ rotulo, valor, unidade }: { rotulo: string; valor: number; unidade: string }) {
  return (
    <View style={{ flex: 1, gap: 2 }}>
      <Text style={s.textoMudo}>{rotulo}</Text>
      <Text style={{ fontFamily: fontes.tituloForte, fontSize: 22, color: cores.navy900 }}>{mb(valor)}</Text>
      <Text style={[s.textoMudo, { fontSize: 12 }]}>{unidade}</Text>
    </View>
  );
}

/** Em dados móveis o teste gasta o plano do assinante e o resultado nem é salvo (RN-34): pede confirmação. */
function confirmarDadosMoveis(): Promise<boolean> {
  return new Promise((resolve) => {
    Alert.alert(
      'Você está em dados móveis',
      'O teste pode usar mais de 1 GB do seu plano de dados e o resultado não será salvo no histórico. Quer continuar?',
      [
        { text: 'Cancelar', style: 'cancel', onPress: () => resolve(false) },
        { text: 'Continuar', onPress: () => resolve(true) },
      ],
      { cancelable: false },
    );
  });
}

export default function Velocidade() {
  const cliente = useQueryClient();
  const contrato = useContratoAtual();
  const historico = useVelocidades();
  const rede = Network.useNetworkState();
  const tipoRede = rede.type === undefined ? undefined : Network.NetworkStateType[rede.type];
  const [fase, setFase] = useState<Fase>('pronto');
  const [progresso, setProgresso] = useState<Progresso | null>(null);
  const [resultado, setResultado] = useState<Resultado | null>(null);
  const [mensagem, setMensagem] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const cancelar = useRef<AbortController | null>(null);
  // A rede pode mudar durante os ~30 s do teste: vale o que ela era no FIM, e qualquer passagem por dados móveis anula.
  const tipoAtual = useRef(tipoRede);
  const passouPorMovel = useRef(false);
  useEffect(() => {
    tipoAtual.current = tipoRede;
    if (fase === 'medindo' && redeMovel(tipoRede)) passouPorMovel.current = true;
  }, [tipoRede, fase]);

  useEffect(() => () => cancelar.current?.abort(), []); // sair da tela interrompe a medição

  const bloqueio =
    urlSpeedtest === null
      ? 'O teste de velocidade não está disponível neste aplicativo.'
      : bloqueioDoContrato(contrato?.situacao) ??
        (rede.isConnected === false ? 'Sem conexão com a internet.' : tipoRede === undefined ? 'Verificando a rede…' : null);

  async function iniciar() {
    if (urlSpeedtest === null) return;
    if (redeMovel(tipoRede) && !(await confirmarDadosMoveis())) return;
    passouPorMovel.current = redeMovel(tipoRede);
    const ctrl = new AbortController();
    cancelar.current = ctrl;
    setFase('medindo');
    setProgresso(null);
    setResultado(null);
    setMensagem(null);
    setAviso(null);
    try {
      const r = await medir(criarTransporte(urlSpeedtest), CONFIG_PADRAO, setProgresso, ctrl.signal);
      setResultado(r);
      setFase('fim');
      const contratoId = useSessao.getState().contratoId;
      if (!passouPorMovel.current && deveEnviarAoHistorico(tipoAtual.current) && contratoId !== null) {
        try {
          await api.registrarVelocidade(contratoId, r);
          void cliente.invalidateQueries({ queryKey: ['velocidades'] });
        } catch {
          setAviso('Não foi possível salvar este teste no histórico.');
        }
      }
    } catch (e) {
      if (e instanceof TesteCancelado) return setFase('pronto');
      setMensagem(e instanceof ServidorIndisponivel ? 'Servidor de teste indisponível. Tente mais tarde.' : mensagemDeErro(e));
      setFase('erro');
    }
  }

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.surface }}>
      <Cabecalho titulo="Teste de velocidade" />
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 12 }}>
        {bloqueio && <Aviso texto={bloqueio} />}
        {redeMovel(tipoRede) && <Aviso texto="Você está em dados móveis: este resultado não representa sua conexão de fibra." />}
        {fase === 'erro' && mensagem && <Aviso texto={mensagem} tipo="erro" />}
        {aviso && <Aviso texto={aviso} />}

        {fase === 'medindo' ? (
          <Cartao>
            <Text style={[s.texto, s.forte]}>{progresso ? ROTULO_ETAPA[progresso.etapa] : 'Preparando…'}</Text>
            <View style={{ height: 8, borderRadius: 4, backgroundColor: cores.divider, overflow: 'hidden' }}>
              <View style={{ width: `${Math.round((progresso?.fracao ?? 0) * 100)}%`, height: 8, backgroundColor: cores.primary }} />
            </View>
            {progresso?.mbps !== undefined && (
              <Text style={{ fontFamily: fontes.tituloForte, fontSize: 28, color: cores.navy900 }}>{mb(progresso.mbps)} Mb/s</Text>
            )}
            <Botao titulo="Cancelar" variante="secundario" onPress={() => cancelar.current?.abort()} />
          </Cartao>
        ) : (
          <Cartao>
            {resultado && fase === 'fim' && (
              <>
                <View style={{ flexDirection: 'row', gap: 12 }}>
                  <Numero rotulo="Download" valor={resultado.download_mbps} unidade="Mb/s" />
                  <Numero rotulo="Upload" valor={resultado.upload_mbps} unidade="Mb/s" />
                </View>
                <View style={{ flexDirection: 'row', gap: 12 }}>
                  <Numero rotulo="Latência" valor={resultado.latencia_ms} unidade="ms" />
                  <Numero rotulo="Jitter" valor={resultado.jitter_ms} unidade="ms" />
                </View>
              </>
            )}
            <Text style={s.textoMudo}>
              O teste usa os dados da sua conexão: de algumas centenas de MB a mais de 1 GB em planos rápidos. Para medir
              sua fibra, use o Wi-Fi do roteador e deixe outros aparelhos parados.
            </Text>
            <Botao
              titulo={fase === 'fim' || fase === 'erro' ? 'Testar de novo' : 'Iniciar teste'}
              desabilitado={bloqueio !== null}
              onPress={() => void iniciar()}
            />
          </Cartao>
        )}

        <Text accessibilityRole="header" style={{ fontFamily: fontes.titulo, fontSize: 15, color: cores.navy900, marginTop: 6, marginHorizontal: 4 }}>
          Últimos testes
        </Text>
        {historico.data && historico.data.length === 0 && <Text style={s.textoMudo}>Nenhum teste salvo ainda.</Text>}
        {historico.data?.map((t) => (
          <Cartao key={t.id}>
            <Text style={[s.texto, s.forte]}>
              ↓ {mb(t.download_mbps)} · ↑ {mb(t.upload_mbps)} Mb/s · {Math.round(t.latencia_ms)} ms
            </Text>
            <Text style={s.textoMudo}>{formatarUltimoUso(t.em)}</Text>
          </Cartao>
        ))}
      </ScrollView>
    </SafeAreaView>
  );
}
