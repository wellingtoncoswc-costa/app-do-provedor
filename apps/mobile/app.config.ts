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
  /** Base do servidor de teste de velocidade do provedor (arquivos HTTP no padrão Speedtest). */
  speedtestUrl?: string;
  /** Telas da Central do Assinante do SGP: cartão e assinatura de termos são feitos lá, sem dados de cartão no app. */
  central?: { cartaoUrl?: string; assinaturasUrl?: string };
  /** ID do projeto no EAS (o `eas init` não grava em app.config.ts dinâmico: copie para cá). */
  easProjectId?: string;
};

const tenantId = process.env.TENANT ?? 'vips-fibra';
const pasta = `./tenants/${tenantId}`;
// Push no Android (FCM): o arquivo do Firebase só tem identificadores públicos e vai no repositório. Sem ele o app
// compila e roda, mas não obtém token de push no Android. A chave secreta da conta de serviço fica só no EAS.
const googleServices = `${pasta}/google-services.json`;
const temGoogleServices = fs.existsSync(path.join(__dirname, googleServices));
const tenant: Tenant = JSON.parse(fs.readFileSync(path.join(__dirname, pasta, 'tenant.json'), 'utf8'));
const producao = process.env.APP_ENV === 'production';

// Fora de produção, API_URL aponta o app para outro BFF (celular real: IP do computador ou túnel; localhost não funciona).
// Em produção a variável é IGNORADA de propósito: um build de loja não pode ter a URL trocada por ambiente.
const apiUrl = producao ? tenant.apiUrl.production : (process.env.API_URL ?? tenant.apiUrl.development);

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
    ...(temGoogleServices ? { googleServicesFile: googleServices } : {}),
    // Sinal e frequência do Wi-Fi (aba Wi-Fi). Sem o plugin do react-native-wifi-reborn de propósito: ele grava
    // entitlements de iOS (HotspotConfiguration, wifi-info) que o app não usa e que exigem capacidades na conta Apple.
    permissions: ['ACCESS_FINE_LOCATION', 'ACCESS_WIFI_STATE'],
  },
  plugins: [
    'expo-router',
    'expo-secure-store',
    'expo-font',
    'expo-local-authentication',
    ['expo-notifications', { defaultChannel: 'default', color: '#062A55' }],
    [
      'expo-image-picker',
      {
        photosPermission: 'Escolha uma foto da galeria para enviar ao atendimento.',
        cameraPermission: 'Tire uma foto para enviar ao atendimento.',
        // NÃO use `false` aqui: o plugin passaria a BLOQUEAR RECORD_AUDIO no Android e apagaria a descrição do
        // microfone no iOS, e a gravação do chat quebraria. O texto é o mesmo do expo-audio.
        microphonePermission: 'Grave uma mensagem de voz para enviar ao atendimento.',
      },
    ],
    ['expo-audio', { microphonePermission: 'Grave uma mensagem de voz para enviar ao atendimento.' }],
    'expo-document-picker',
    ['expo-splash-screen', { image: `${pasta}/splash.png`, backgroundColor: tenant.corFundoIcone, imageWidth: 180 }],
  ],
  experiments: { typedRoutes: true },
  extra: {
    tenantId: tenant.id,
    apiUrl,
    contatoWhatsApp: tenant.contatoWhatsApp,
    speedtestUrl: tenant.speedtestUrl,
    central: tenant.central,
    ...(tenant.easProjectId ? { eas: { projectId: tenant.easProjectId } } : {}),
  },
});
