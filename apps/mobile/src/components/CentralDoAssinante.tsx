import Constants from 'expo-constants';
import { Linking, Text } from 'react-native';

import { Botao, Cartao, s } from './ui';

type Central = { cartaoUrl?: string; assinaturasUrl?: string };
const central = (Constants.expoConfig?.extra as { central?: Central } | undefined)?.central;

/**
 * Cartão e assinatura de termos são feitos na Central do Assinante do SGP (a Central web da Vip's pede só o CPF/CNPJ): o
 * app não recebe nem guarda dados de cartão (RN-14) e a API de assinaturas do SGP exige credenciais que o app não tem
 * (RN-23). Sem URL https no tenant o bloco não aparece.
 */
export function CentralDoAssinante({ destino, titulo, texto, botao }: { destino: keyof Central; titulo: string; texto: string; botao: string }) {
  const url = central?.[destino];
  if (!url?.startsWith('https://')) return null;
  return (
    <Cartao>
      <Text style={[s.texto, s.forte]}>{titulo}</Text>
      <Text style={s.textoMudo}>{texto}</Text>
      <Botao titulo={botao} variante="secundario" onPress={() => Linking.openURL(url)} />
    </Cartao>
  );
}
