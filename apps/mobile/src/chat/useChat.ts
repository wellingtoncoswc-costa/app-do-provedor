import * as Crypto from 'expo-crypto';
import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from 'react';
import { AppState } from 'react-native';

import { api, mensagemDeErro, renovarSessao, urlWebSocketChat } from '../api/client';
import { ErroApi } from '../api/tipos';
import { useSessao } from '../session/store';
import type { ArquivoLocal } from './anexos';
import { ESTADO_INICIAL, itensDaLista, reduzir, ultimoId } from './mensagens';
import { ChatSocket, type EstadoSocket } from './socket';

const POR_PAGINA = 100;

/** Chat do app (RF-050, RF-053): histórico + tempo real. O texto vem SEMPRE do histórico; o socket só sinaliza. */
export function useChat() {
  const [estado, dispatch] = useReducer(reduzir, ESTADO_INICIAL);
  const [conexao, setConexao] = useState<EstadoSocket>('conectando');
  const [indisponivel, setIndisponivel] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const ultimo = useRef(0);
  const buscando = useRef(false);
  const repetir = useRef(false);
  const socket = useRef<ChatSocket | null>(null);

  const tratarErro = useCallback((e: unknown) => {
    if (e instanceof ErroApi && e.codigo === 'CHAT_INDISPONIVEL' && (e.status === 403 || e.status === 503)) {
      setIndisponivel(true); // fora do piloto ou chat desligado
      return;
    }
    setErro(mensagemDeErro(e));
  }, []);

  /** Busca o que falta do histórico (id > último). Uma busca por vez; se chegar sinal no meio, repete ao terminar. */
  const buscar = useCallback(async () => {
    if (buscando.current) {
      repetir.current = true;
      return;
    }
    buscando.current = true;
    try {
      do {
        repetir.current = false;
        let mais = true;
        while (mais) {
          const novas = await api.chatHistorico(ultimo.current);
          dispatch({ tipo: 'historico', mensagens: novas });
          ultimo.current = Math.max(ultimo.current, ultimoId(novas));
          mais = novas.length >= POR_PAGINA;
        }
      } while (repetir.current);
      setErro(null);
    } catch (e) {
      tratarErro(e);
    } finally {
      buscando.current = false;
    }
  }, [tratarErro]);

  useEffect(() => {
    // A busca é assíncrona: o estado só muda depois do await (não há setState síncrono aqui).
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void buscar();
    const s = new ChatSocket({
      url: urlWebSocketChat(),
      obterToken: async () => useSessao.getState().accessToken,
      renovar: renovarSessao,
      aoPronto: () => void buscar(), // cobre o que chegou enquanto estava desconectado
      aoNova: () => void buscar(),
      aoEstado: (e) => {
        setConexao(e);
        if (e === 'indisponivel') setIndisponivel(true);
      },
    });
    socket.current = s;
    s.iniciar();
    const sub = AppState.addEventListener('change', (st) => {
      if (st === 'active') {
        void buscar();
        s.iniciar(); // no-op se já estiver ativo
      }
    });
    return () => {
      sub.remove();
      s.parar();
      socket.current = null;
    };
  }, [buscar]);

  const transmitir = useCallback(
    async (clientMsgId: string, texto: string, anexo?: ArquivoLocal) => {
      try {
        if (anexo) await api.chatAnexar(anexo, clientMsgId, texto || undefined);
        else await api.chatEnviar(texto, clientMsgId);
        await buscar(); // a mensagem entra pelo histórico; só então o "pendente" some (sem piscar)
        dispatch({ tipo: 'enviado', clientMsgId });
        setErro(null);
      } catch (e) {
        dispatch({ tipo: 'falhou', clientMsgId });
        tratarErro(e);
      }
    },
    [buscar, tratarErro],
  );

  const enviar = useCallback(
    (texto: string) => {
      const limpo = texto.trim();
      if (!limpo || limpo.length > 2000) return;
      const clientMsgId = Crypto.randomUUID();
      dispatch({ tipo: 'enviar', clientMsgId, texto: limpo, agora: Date.now() });
      void transmitir(clientMsgId, limpo);
    },
    [transmitir],
  );

  /** Foto, PDF ou áudio, com a legenda opcional. O arquivo fica no pendente para o reenvio usar o mesmo client_msg_id. */
  const enviarAnexo = useCallback(
    (arquivo: ArquivoLocal, legenda = '') => {
      const clientMsgId = Crypto.randomUUID();
      const texto = legenda.trim().slice(0, 500);
      dispatch({ tipo: 'enviar', clientMsgId, texto, agora: Date.now(), anexo: arquivo });
      void transmitir(clientMsgId, texto, arquivo);
    },
    [transmitir],
  );

  const reenviar = useCallback(
    (clientMsgId: string, texto: string, anexo?: ArquivoLocal) => {
      dispatch({ tipo: 'reenviar', clientMsgId });
      void transmitir(clientMsgId, texto, anexo); // mesmo client_msg_id: o AbbyChat não duplica
    },
    [transmitir],
  );

  const avisar = useCallback((mensagem: string | null) => setErro(mensagem), []);

  const itens = useMemo(() => itensDaLista(estado, new Date()), [estado]);
  return { itens, conexao, indisponivel, erro, carregado: estado.carregado, enviar, enviarAnexo, reenviar, avisar };
}
