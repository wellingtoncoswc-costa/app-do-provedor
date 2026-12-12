import Constants from 'expo-constants';

/** Base do servidor de teste do tenant (arquivos HTTP no padrão Speedtest). Nulo = teste indisponível neste build. */
export const urlSpeedtest: string | null =
  ((Constants.expoConfig?.extra ?? {}) as { speedtestUrl?: string }).speedtestUrl?.replace(/\/$/, '') ?? null;
