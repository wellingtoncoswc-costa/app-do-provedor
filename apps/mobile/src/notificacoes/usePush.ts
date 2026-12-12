import { useQueryClient } from '@tanstack/react-query';
import Constants from 'expo-constants';
import * as Notifications from 'expo-notifications';
import { AndroidImportance } from 'expo-notifications';
import { router } from 'expo-router';
import { useEffect } from 'react';
import { AppState, Platform } from 'react-native';

import { api } from '../api/client';
import { useSessao } from '../session/store';
import { destinoDaNotificacao, rotaDoDestino } from './destino';

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: false,
    shouldSetBadge: false,
  }),
});

let tratado: string | null = null; // identificador do último toque já tratado

/** `pedir`: só na primeira vez (mostra o diálogo do sistema); ao voltar ao app só registra se já houver permissão. */
async function registrar(pedir: boolean): Promise<void> {
  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('default', {
      name: 'Avisos',
      importance: AndroidImportance.DEFAULT,
    });
  }
  const atual = await Notifications.getPermissionsAsync();
  const permissao = atual.status === 'granted' || !pedir ? atual : await Notifications.requestPermissionsAsync();
  if (permissao.status !== 'granted') return; // sem permissão a central continua funcionando
  const extra = Constants.expoConfig?.extra as { eas?: { projectId?: string } } | undefined;
  const projectId = extra?.eas?.projectId ?? Constants.easConfig?.projectId;
  if (!projectId) return;
  const token = (await Notifications.getExpoPushTokenAsync({ projectId })).data;
  await api.registrarPush(token, Platform.OS === 'ios' ? 'ios' : 'android');
}

/** Pede a permissão, registra o token deste aparelho e abre a tela certa quando o assinante toca no push. */
export function usePush(): void {
  const cliente = useQueryClient();
  const ultima = Notifications.useLastNotificationResponse();

  useEffect(() => {
    registrar(true).catch(() => undefined); // falha de push nunca atrapalha o uso do app
    // voltar ao app: pega a permissão dada nos ajustes do sistema e renova o token que o servidor guarda por 90 dias
    const sub = AppState.addEventListener('change', (e) => {
      if (e === 'active') registrar(false).catch(() => undefined);
    });
    return () => sub.remove();
  }, []);

  useEffect(() => {
    const sub = Notifications.addNotificationReceivedListener(() => {
      void cliente.invalidateQueries({ queryKey: ['notificacoes'] });
    });
    return () => sub.remove();
  }, [cliente]);

  useEffect(() => {
    if (!ultima || ultima.actionIdentifier !== Notifications.DEFAULT_ACTION_IDENTIFIER) return;
    // o hook devolve o último toque pelo resto da vida do app: sem isto, um novo login repetiria o mesmo toque
    const id = ultima.notification.request.identifier;
    if (id === tratado) return;
    tratado = id;
    const dados = ultima.notification.request.content.data;
    const idCentral = (dados as { id?: unknown } | undefined)?.id;
    if (typeof idCentral === 'string') {
      api.marcarLidas({ ids: [idCentral] }).then(() => cliente.invalidateQueries({ queryKey: ['notificacoes'] })).catch(() => undefined);
    }
    router.push(rotaDoDestino(destinoDaNotificacao(dados)));
  }, [ultima, cliente]);
}

/** Logout deste aparelho: tira o token do servidor (para de receber push) e encerra a sessão. */
export async function sairRemovendoPush(): Promise<void> {
  await api.removerPush().catch(() => undefined);
  await useSessao.getState().sair();
}
