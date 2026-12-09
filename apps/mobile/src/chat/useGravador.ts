import { AudioModule, RecordingPresets, setAudioModeAsync, useAudioRecorder } from 'expo-audio';
import { useCallback, useEffect, useRef, useState } from 'react';

import { type ArquivoLocal, DURACAO_MAX_AUDIO_S } from './anexos';

/** Gravador de mensagem de voz (m4a, até 3 min). O limite é conferido por um temporizador, não por efeito. */
export function useGravador(aoLimite: () => void) {
  const rec = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const [gravando, setGravando] = useState(false);
  const [segundos, setSegundos] = useState(0);
  const [erro, setErro] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const pararTimer = useCallback(() => {
    if (timer.current) clearInterval(timer.current);
    timer.current = null;
  }, []);
  useEffect(() => pararTimer, [pararTimer]);

  const iniciar = useCallback(async (): Promise<boolean> => {
    setErro(null);
    const p = await AudioModule.requestRecordingPermissionsAsync();
    if (!p.granted) {
      setErro('Permita o uso do microfone nas configurações do celular para gravar áudio.');
      return false;
    }
    await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
    await rec.prepareToRecordAsync();
    rec.record();
    setSegundos(0);
    setGravando(true);
    timer.current = setInterval(() => {
      const s = Math.floor(rec.currentTime);
      setSegundos(s);
      if (s >= DURACAO_MAX_AUDIO_S) aoLimite();
    }, 500);
    return true;
  }, [rec, aoLimite]);

  /** Termina e devolve o áudio gravado (ou null se não houver arquivo). */
  const parar = useCallback(async (): Promise<ArquivoLocal | null> => {
    pararTimer();
    const duracaoS = Math.min(Math.ceil(rec.currentTime), DURACAO_MAX_AUDIO_S);
    setGravando(false);
    await rec.stop();
    await setAudioModeAsync({ allowsRecording: false });
    return rec.uri ? { uri: rec.uri, nome: 'mensagem-de-voz.m4a', mime: 'audio/mp4', categoria: 'audio', duracaoS } : null;
  }, [rec, pararTimer]);

  const cancelar = useCallback(async () => {
    pararTimer();
    setGravando(false);
    await rec.stop();
    await setAudioModeAsync({ allowsRecording: false });
  }, [rec, pararTimer]);

  return { gravando, segundos, erro, iniciar, parar, cancelar };
}
