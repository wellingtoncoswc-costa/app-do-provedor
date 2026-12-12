/** `tipo` é o `NetworkStateType` do expo-network em texto ('WIFI', 'CELLULAR', ...). */
export const redeMovel = (tipo: string | undefined): boolean => tipo === 'CELLULAR';

/** RN-34: só Wi-Fi e cabo entram no histórico; dados móveis e rede não identificada ficam de fora. */
export const deveEnviarAoHistorico = (tipo: string | undefined): boolean => tipo === 'WIFI' || tipo === 'ETHERNET';

/** P-07: contrato suspenso não faz teste de velocidade. */
export function bloqueioDoContrato(situacao: string | undefined): string | null {
  return situacao === 'suspenso' ? 'O teste de velocidade fica indisponível enquanto o contrato está suspenso.' : null;
}
