/**
 * Marca do tenant no código. Imagens precisam de `require` estático no React Native,
 * então cada tenant tem este arquivo apontando para a própria pasta em tenants/<id>/.
 * Para um novo provedor: duplique a pasta do tenant e troque os caminhos abaixo no build dele.
 */
import Constants from 'expo-constants';

export const marca = {
  logoAzul: require('../../tenants/vips-fibra/logo-azul.png'),
  logoBranca: require('../../tenants/vips-fibra/logo-branca.png'),
  simbolo: require('../../tenants/vips-fibra/simbolo.png'),
  nomeApp: Constants.expoConfig?.name ?? "Vip's Fibra Cliente",
  nomeProvedor: "Vip's Fibra",
};
