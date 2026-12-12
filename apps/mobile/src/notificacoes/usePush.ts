import { useQueryClient } from '@tanstack/react-query';
import Constants from 'expo-constants';
import * as Notifications from 'expo-notifications';
import { AndroidImportance } from 'expo-notifications';
import { router } from 'expo-router';
import { useEffect } from 'react';
import { Platform } from 'react-native';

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

async function registrar(): Promise<void> {
  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('default', {
      name: 'Avisos',
      importance: AndroidImportance.DEFAULT,
    });
  }
  const atual = await Notifications.getPermissionsAsync();
  const permissao = atual.status === 'granted' ? atual : await Notifications.requestPermissionsAsync();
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
    registrar().catch(() => undefined); // falha de push nunca atrapalha o uso do app
  }, []);

  useEffect(() => {
    const sub = Notifications.addNotificationReceivedListener(() => {
      void cliente.invalidateQueries({ queryKey: ['notificacoes'] });
    });
    return () => sub.remove();
  }, [cliente]);

  useEffect(() => {
    if (!ultima || ultima.actionIdentifier !== Notifications.DEFAULT_ACTION_IDENTIFIER) return;
    router.push(rotaDoDestino(destinoDaNotificacao(ultima.notification.request.content.data)));
  }, [ultima]);
}

/** Logout deste aparelho: tira o token do servidor (para de receber push) e encerra a sessão. */
export async function sairRemovendoPush(): Promise<void> {
  await api.removerPush().catch(() => undefined);
  await useSessao.getState().sair();
}
