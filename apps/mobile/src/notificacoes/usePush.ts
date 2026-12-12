import { useQueryClient } from '@tanstack/react-query';
import Constants from 'expo-constants';
import * as Notifications from 'expo-notifications';
import { AndroidImportance } from 'expo-notifications';
import { router } from 'expo-router';
import * as SecureStore from 'expo-secure-store';
import { useEffect } from 'react';
import { Alert, AppState, Linking, Platform } from 'react-native';

import { api } from '../api/client';
import { aoSairAvisar, CHAVE_PUSH_RECUSADO } from '../session/store';
import { destinoDaNotificacao, rotaDoDestino } from './destino';

let naCentral = false;
/** A tela de notificações avisa que está aberta: um push em primeiro plano não precisa de banner por cima dela. */
export function definirNaCentral(aberta: boolean): void {
  naCentral = aberta;
}

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: !naCentral,
    shouldShowList: true,
    shouldPlaySound: false,
    shouldSetBadge: false,
  }),
});

// Todo `sair()` da sessão tira o token deste aparelho do servidor (no máximo 3 s de espera).
aoSairAvisar(() => api.removerPush());

let tratado: string | null = null; // identificador do último toque já tratado

export type StatusPush = 'ativo' | 'negado' | 'indefinido';

export async function statusPush(): Promise<StatusPush> {
  const p = await Notifications.getPermissionsAsync();
  return p.status === 'granted' ? 'ativo' : p.canAskAgain === false ? 'negado' : 'indefinido';
}

async function registrarToken(): Promise<void> {
  if (Platform.OS === 'android') {
    await Notifications.setNotificationChannelAsync('default', { name: 'Avisos', importance: AndroidImportance.DEFAULT });
  }
  const extra = Constants.expoConfig?.extra as { eas?: { projectId?: string } } | undefined;
  const projectId = extra?.eas?.projectId ?? Constants.easConfig?.projectId;
  if (!projectId) return;
  const token = (await Notifications.getExpoPushTokenAsync({ projectId })).data;
  await api.registrarPush(token, Platform.OS === 'ios' ? 'ios' : 'android');
}

function explicarEPerguntar(): Promise<boolean> {
  return new Promise((resolve) => {
    Alert.alert(
      'Receber avisos?',
      'Avisamos quando sua fatura é gerada ou está perto de vencer, e quando o suporte responde. Você pode mudar isso depois.',
      [
        { text: 'Agora não', style: 'cancel', onPress: () => resolve(false) },
        { text: 'Ativar', onPress: () => resolve(true) },
      ],
      { cancelable: false },
    );
  });
}

/**
 * `perguntar`: ao entrar, explica antes do diálogo do sistema (uma vez; "agora não" é lembrado).
 * `silencioso`: ao voltar ao app, só renova o token se já houver permissão.
 * `forcar`: botão nas preferências; se o sistema não deixa mais perguntar, abre os ajustes.
 */
async function registrar(modo: 'perguntar' | 'silencioso' | 'forcar'): Promise<void> {
  let p = await Notifications.getPermissionsAsync();
  if (p.status !== 'granted') {
    if (modo === 'silencioso') return;
    if (p.canAskAgain === false) {
      if (modo === 'forcar') await Linking.openSettings();
      return;
    }
    if (modo === 'perguntar') {
      if (await SecureStore.getItemAsync(CHAVE_PUSH_RECUSADO)) return;
      if (!(await explicarEPerguntar())) {
        await SecureStore.setItemAsync(CHAVE_PUSH_RECUSADO, '1');
        return;
      }
    } else {
      await SecureStore.deleteItemAsync(CHAVE_PUSH_RECUSADO);
    }
    p = await Notifications.requestPermissionsAsync();
    if (p.status !== 'granted') return; // sem permissão a central continua funcionando
  }
  await registrarToken();
}

/** Botão "Ativar notificações" das preferências. */
export function ativarNotificacoes(): Promise<void> {
  return registrar('forcar');
}

/** Registra o token deste aparelho e abre a tela certa quando o assinante toca no push. */
export function usePush(): void {
  const cliente = useQueryClient();
  const ultima = Notifications.useLastNotificationResponse();

  useEffect(() => {
    registrar('perguntar').catch(() => undefined); // falha de push nunca atrapalha o uso do app
    // voltar ao app: pega a permissão dada nos ajustes do sistema e renova o token que o servidor guarda por 90 dias
    const sub = AppState.addEventListener('change', (e) => {
      if (e === 'active') registrar('silencioso').catch(() => undefined);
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
      api
        .marcarLidas({ ids: [idCentral] })
        .then(() => cliente.invalidateQueries({ queryKey: ['notificacoes'] }))
        .catch(() => undefined);
    }
    router.push(rotaDoDestino(destinoDaNotificacao(dados)));
  }, [ultima, cliente]);
}
