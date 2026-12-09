/**
 * Porta de entrada: retoma a sessão salva (com biometria, se ativada — RN-04)
 * ou leva ao login.
 */
import * as LocalAuthentication from 'expo-local-authentication';
import { Redirect } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, View } from 'react-native';

import { api, renovarSessao } from '../api/client';
import { biometriaAtiva, lerRefresh, useSessao } from '../session/store';
import { cores } from '../theme';

type Destino = '/login' | '/contratos' | '/inicio';

export default function Entrada() {
  const [destino, setDestino] = useState<Destino | null>(null);

  useEffect(() => {
    (async () => {
      if (!(await lerRefresh())) return setDestino('/login');
      if (await biometriaAtiva()) {
        const r = await LocalAuthentication.authenticateAsync({ promptMessage: 'Entrar no app' });
        if (!r.success) return setDestino('/login');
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
