/**
 * Configuração do app por tenant (white-label, RN-70).
 * Um build por provedor: TENANT=vips-fibra npx expo start
 * Ícone, nome, bundle id e URL da API vêm de tenants/<id>/tenant.json.
 */
import type { ConfigContext, ExpoConfig } from 'expo/config';
import fs from 'node:fs';
import path from 'node:path';

type Tenant = {
  id: string;
  nomeApp: string;
  slug: string;
  scheme: string;
  bundleId: string;
  corFundoIcone: string;
  apiUrl: { development: string; production: string };
  contatoWhatsApp: string;
};

const tenantId = process.env.TENANT ?? 'vips-fibra';
const pasta = `./tenants/${tenantId}`;
const tenant: Tenant = JSON.parse(fs.readFileSync(path.join(__dirname, pasta, 'tenant.json'), 'utf8'));
const producao = process.env.APP_ENV === 'production';

export default ({ config }: ConfigContext): ExpoConfig => ({
  ...config,
  name: tenant.nomeApp,
  slug: tenant.slug,
  scheme: tenant.scheme,
  version: '0.1.0',
  orientation: 'portrait',
  userInterfaceStyle: 'light',
  icon: `${pasta}/icon.png`,
  ios: {
    bundleIdentifier: tenant.bundleId,
    supportsTablet: false,
    infoPlist: {
      NSFaceIDUsageDescription: 'Use o Face ID para entrar no app sem digitar o código.',
    },
  },
  android: {
    package: tenant.bundleId,
    adaptiveIcon: { foregroundImage: `${pasta}/adaptive-foreground.png`, backgroundColor: tenant.corFundoIcone },
  },
  plugins: [
    'expo-router',
    'expo-secure-store',
    'expo-font',
    'expo-local-authentication',
    ['expo-splash-screen', { image: `${pasta}/splash.png`, backgroundColor: tenant.corFundoIcone, imageWidth: 180 }],
  ],
  experiments: { typedRoutes: true },
  extra: {
    tenantId: tenant.id,
    apiUrl: producao ? tenant.apiUrl.production : tenant.apiUrl.development,
    contatoWhatsApp: tenant.contatoWhatsApp,
  },
});
