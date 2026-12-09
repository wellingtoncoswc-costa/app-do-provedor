import { Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { cores } from '../theme';
import { Aviso, s } from './ui';

/** Tela provisória para módulos das próximas fases (docs/06 §8). */
export function EmBreve({ titulo, fase, descricao }: { titulo: string; fase: string; descricao: string }) {
  return (
    <SafeAreaView edges={['top']} style={{ flex: 1, backgroundColor: cores.background }}>
      <View style={{ padding: 20, gap: 16 }}>
        <Text accessibilityRole="header" style={[s.titulo, { fontSize: 24 }]}>{titulo}</Text>
        <Aviso texto={`${descricao} Disponível na ${fase}.`} />
      </View>
    </SafeAreaView>
  );
}
