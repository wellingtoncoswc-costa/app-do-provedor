/**
 * Porta de entrada: retoma a sessão salva (com biometria, se ativada — RN-04)
 * ou leva ao login.
 */
import { Redirect } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Alert, View } from 'react-native';

import { api, renovarSessao } from '../api/client';
import { biometriaAtiva, lerRefresh, tratarBiometriaInvalidada, useSessao, verificarBiometria } from '../session/store';
import { cores } from '../theme';

type Destino = '/login' | '/contratos' | '/inicio';

export default function Entrada() {
  const [destino, setDestino] = useState<Destino | null>(null);

  useEffect(() => {
    (async () => {
      if (!(await lerRefresh())) return setDestino('/login');
      if (await biometriaAtiva()) {
        const b = await verificarBiometria();
        if (b === 'invalidada') {
          await tratarBiometriaInvalidada(); // RN-04: as biometrias do aparelho mudaram
          Alert.alert(
            'Biometria alterada',
            'As biometrias deste aparelho mudaram. Por segurança, entre de novo com o código enviado a você.',
          );
          return setDestino('/login');
        }
        if (b === 'cancelada') return setDestino('/login'); // "entrar com código"; a sessão guardada continua
      }
      if (!(await renovarSessao())) return setDestino('/login');
      try {
        const contratos = await api.contratos();
        useSessao.setState({ contratos });
        const { contratoId } = useSessao.getState();
        const valido = contratos.some((c) => c.id === contratoId);
        if (!valido && contratos.length === 1) await useSessao.getState().escolherContrato(contratos[0].id);
        setDestino(valido || contratos.length === 1 ? '/inicio' : '/contratos');
      } catch {
        setDestino('/login');
      }
    })();
  }, []);

  if (destino) return <Redirect href={destino} />;
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: cores.navy900 }}>
      <ActivityIndicator color="#FFFFFF" />
    </View>
  );
}
