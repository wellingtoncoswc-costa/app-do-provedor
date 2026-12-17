import { PermissionsAndroid, Platform } from 'react-native';
import WifiManager from 'react-native-wifi-reborn';

import type { Leitor } from './lerSinal';

export const leitorDoCelular: Leitor = {
  plataforma: Platform.OS,
  permitir: async () =>
    (await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION, {
      title: 'Localização para medir o Wi-Fi',
      message: 'O Android só deixa o app ler a força do sinal do Wi-Fi com a localização liberada. O app não guarda onde você está.',
      buttonPositive: 'Permitir',
      buttonNegative: 'Agora não',
    })) === PermissionsAndroid.RESULTS.GRANTED,
  sinal: () => WifiManager.getCurrentSignalStrength(),
  frequencia: () => WifiManager.getFrequency(),
};
