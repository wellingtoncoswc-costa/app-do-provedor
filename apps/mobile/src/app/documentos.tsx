/**
 * Documentos (RF-020, RF-021): notas fiscais em PDF e contrato/termos. Design 14 (`Documentos.dc.html`).
 * Sem XML (a Vip's emite nota modelo 21) e sem termo de cancelamento. A assinatura de termos é feita na Central do SGP.
 * O app nunca recebe URL: baixa pelo BFF, com o contrato da sessão, para o cache (que o RF-009 apaga).
 */
import { router } from 'expo-router';
import { useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { baixarDocumentoLocal, caminhoDocumento, caminhoNota, mensagemDeErro } from '../api/client';
import { useDocumentos } from '../api/hooks';
import type { DocumentoContrato, NotaFiscal } from '../api/tipos';
import { CentralDoAssinante } from '../components/CentralDoAssinante';
import { Icone } from '../components/Icone';
import { Aviso, Botao, Cabecalho, s } from '../components/ui';
import { detalheNota, nomeArquivoDocumento, nomeArquivoNota, notasVisiveis, rotuloNota } from '../documentos/documentos';
import { abrirArquivo } from '../lib/abrir';
import { useSessao } from '../session/store';
import { cores, fontes, raio } from '../theme';

const CARTAO = { backgroundColor: cores.surface, borderRadius: raio.lg, paddingHorizontal: 16 } as const;

function Titulo({ texto }: { texto: string }) {
  return (
    <Text accessibilityRole="header" style={{ fontFamily: fontes.titulo, fontSize: 15, color: cores.navy900, marginTop: 6, marginHorizontal: 4 }}>
      {texto}
    </Text>
  );
}

function Linha({ titulo, detalhe, acao, rotuloAcao, ocupado, ultima, onPress }: {
  titulo: string;
  detalhe?: string;
  acao?: string;
  rotuloAcao: string;
  ocupado: boolean;
  ultima: boolean;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={rotuloAcao}
      disabled={ocupado}
      onPress={onPress}
      style={{ minHeight: 56, flexDirection: 'row', alignItems: 'center', gap: 8, paddingVertical: 10, borderBottomWidth: ultima ? 0 : 1, borderBottomColor: cores.divider }}
    >
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={[s.texto, s.forte, { fontSize: 14 }]}>{titulo}</Text>
        {detalhe && <Text style={[s.textoMudo, { fontSize: 12 }]}>{detalhe}</Text>}
      </View>
      {ocupado ? (
        <ActivityIndicator color={cores.primary} />
      ) : acao ? (
        <View style={{ minHeight: 36, minWidth: 52, borderRadius: 10, borderWidth: 1.5, borderColor: cores.inputBorder, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 10 }}>
          <Text style={[s.texto, s.forte, { fontSize: 13, color: cores.primary }]}>{acao}</Text>
        </View>
      ) : (
        <Icone nome="seta" cor={cores.textMuted} tamanho={18} />
      )}
    </Pressable>
  );
}

export default function Documentos() {
  const contratoId = useSessao((e) => e.contratoId);
  const docs = useDocumentos();
  const [todas, setTodas] = useState(false);
  const [abrindo, setAbrindo] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  async function abrirPdf(chave: string, caminho: string, nomeLocal: string, reutilizar: boolean) {
    if (contratoId === null || abrindo) return;
    setErro(null);
    setAbrindo(chave);
    try {
      await abrirArquivo(await baixarDocumentoLocal(caminho, nomeLocal, reutilizar), 'application/pdf');
    } catch (e) {
      setErro(mensagemDeErro(e));
    } finally {
      setAbrindo(null);
    }
  }

  const abrirNota = (n: NotaFiscal) =>
    contratoId !== null && abrirPdf(`n-${n.id}`, caminhoNota(contratoId, n.id), nomeArquivoNota(n.id), true);

  function abrirDocumento(d: DocumentoContrato) {
    if (contratoId === null) return;
    if (d.formato === 'texto') {
      router.push({ pathname: '/documento-texto', params: { tipo: d.tipo, titulo: d.titulo } });
      return;
    }
    void abrirPdf(`d-${d.tipo}`, caminhoDocumento(contratoId, d.tipo), nomeArquivoDocumento(d.tipo), false);
  }

  const notas = docs.data?.notas ?? [];
  const visiveis = notasVisiveis(notas, todas);
  const temMais = notas.length > visiveis.length || todas; // 'Ver todas' ou 'Mostrar menos'

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: cores.surface }}>
      <Cabecalho titulo="Documentos" />
      <ScrollView style={{ backgroundColor: cores.background }} contentContainerStyle={{ padding: 16, gap: 12 }}>
        {erro && <Aviso texto={erro} tipo="erro" />}
        {docs.isPending && <ActivityIndicator accessibilityLabel="Carregando documentos" color={cores.primary} />}
        {docs.isError && (
          <>
            <Aviso texto={mensagemDeErro(docs.error)} tipo="erro" />
            <Botao titulo="Tentar de novo" variante="secundario" onPress={() => void docs.refetch()} />
          </>
        )}
        {docs.data && (
          <>
            <Titulo texto="Notas fiscais" />
            <View style={CARTAO}>
              {visiveis.length === 0 ? (
                <Text style={[s.textoMudo, { paddingVertical: 16 }]}>Ainda não há notas fiscais para este contrato.</Text>
              ) : (
                visiveis.map((n, i) => (
                  <Linha
                    key={n.id}
                    titulo={rotuloNota(n)}
                    detalhe={detalheNota(n)}
                    acao="PDF"
                    rotuloAcao={`Abrir ${rotuloNota(n)} em PDF`}
                    ocupado={abrindo === `n-${n.id}`}
                    ultima={i === visiveis.length - 1 && !temMais}
                    onPress={() => void abrirNota(n)}
                  />
                ))
              )}
              {temMais ? (
                <Pressable accessibilityRole="button" onPress={() => setTodas((v) => !v)} style={{ minHeight: 48, justifyContent: 'center', alignItems: 'center' }}>
                  <Text style={[s.texto, s.forte, { color: cores.primary, fontSize: 14 }]}>{todas ? 'Mostrar menos' : 'Ver todas as notas'}</Text>
                </Pressable>
              ) : null}
            </View>
            <Titulo texto="Contrato e termos" />
            <View style={CARTAO}>
              {docs.data.contrato.map((d, i) => (
                <Linha
                  key={d.tipo}
                  titulo={d.titulo}
                  rotuloAcao={`Abrir ${d.titulo}`}
                  ocupado={abrindo === `d-${d.tipo}`}
                  ultima={i === docs.data.contrato.length - 1}
                  onPress={() => abrirDocumento(d)}
                />
              ))}
            </View>
            <CentralDoAssinante
              destino="assinaturasUrl"
              titulo="Assinatura digital"
              texto="Termos e contratos que precisam de assinatura são assinados na Central do Assinante, com seu CPF e sua senha da central. O PDF assinado também fica lá."
              botao="Assinar na Central do Assinante"
            />
          </>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
