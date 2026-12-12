import { Redirect, Tabs } from 'expo-router';

import { Icone, type NomeIcone } from '../../components/Icone';
import { usePush } from '../../notificacoes/usePush';
import { useSessao } from '../../session/store';
import { cores, fontes } from '../../theme';

const ABAS: { nome: string; titulo: string; icone: NomeIcone }[] = [
  { nome: 'inicio', titulo: 'Início', icone: 'inicio' },
  { nome: 'faturas', titulo: 'Faturas', icone: 'faturas' },
  { nome: 'suporte', titulo: 'Suporte', icone: 'suporte' },
  { nome: 'wifi', titulo: 'Wi-Fi', icone: 'wifi' },
  { nome: 'conta', titulo: 'Conta', icone: 'conta' },
];

export default function LayoutApp() {
  const { accessToken, contratoId } = useSessao();
  if (!accessToken) return <Redirect href="/login" />;
  if (contratoId === null) return <Redirect href="/contratos" />;
  return <Abas />;
}

/** Só existe com sessão e contrato: é aqui que o app registra o push (hooks não podem ficar depois de um `return`). */
function Abas() {
  usePush();
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: cores.primary,
        tabBarInactiveTintColor: cores.tabInactive,
        tabBarLabelStyle: { fontFamily: fontes.textoForte, fontSize: 11 },
        tabBarStyle: { height: 76, paddingTop: 8, borderTopColor: '#E3E9F1' },
      }}
    >
      {ABAS.map((a) => (
        <Tabs.Screen
          key={a.nome}
          name={a.nome}
          options={{ title: a.titulo, tabBarIcon: ({ color }) => <Icone nome={a.icone} cor={String(color)} /> }}
        />
      ))}
    </Tabs>
  );
}
