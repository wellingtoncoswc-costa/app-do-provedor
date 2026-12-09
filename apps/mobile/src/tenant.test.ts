/** Configuração por tenant: nada de placeholder em produção e a URL da API de produção não pode ser trocada. */
import fs from 'node:fs';
import path from 'node:path';

const RAIZ = path.join(__dirname, '..', 'tenants');
const ids = fs.readdirSync(RAIZ).filter((d) => fs.existsSync(path.join(RAIZ, d, 'tenant.json')));
const ler = (id: string) => JSON.parse(fs.readFileSync(path.join(RAIZ, id, 'tenant.json'), 'utf8'));

type Extra = { tenantId: string; apiUrl: string; eas?: { projectId: string } };

function configurar(env: Record<string, string | undefined>): Extra {
  const antes = { ...process.env };
  for (const k of ['TENANT', 'APP_ENV', 'API_URL']) delete process.env[k];
  Object.assign(process.env, env);
  try {
    let extra: Extra | undefined;
    jest.isolateModules(() => {
      // eslint-disable-next-line @typescript-eslint/no-require-imports
      const fabrica = require('../app.config').default as (c: { config: object }) => { extra: Extra };
      extra = fabrica({ config: {} }).extra;
    });
    return extra as Extra;
  } finally {
    process.env = antes;
  }
}

describe.each(ids)('tenant %s', (id) => {
  const t = ler(id);

  it('tem a URL da API de produção em https, sem placeholder nem localhost', () => {
    expect(t.apiUrl.production).toMatch(/^https:\/\/[a-z0-9.-]+\.[a-z]{2,}$/);
    expect(t.apiUrl.production).not.toMatch(/localhost|127\.0\.0\.1|[[\]]/);
  });

  it('tem bundle id válido e identificadores sem placeholder', () => {
    expect(t.bundleId).toMatch(/^[a-z][a-z0-9]*(\.[a-z][a-z0-9]*)+$/);
    for (const campo of ['id', 'nomeApp', 'slug', 'scheme', 'bundleId']) expect(t[campo]).not.toMatch(/[[\]]/);
  });
});

describe('app.config', () => {
  it('em produção usa a URL de produção do tenant', () => {
    const t = ler('vips-fibra');
    expect(configurar({ TENANT: 'vips-fibra', APP_ENV: 'production' }).apiUrl).toBe(t.apiUrl.production);
  });

  it('em desenvolvimento usa a URL de desenvolvimento do tenant', () => {
    const t = ler('vips-fibra');
    expect(configurar({ TENANT: 'vips-fibra', APP_ENV: 'development' }).apiUrl).toBe(t.apiUrl.development);
  });

  it('em desenvolvimento a API_URL sobrescreve (celular real aponta para o IP do computador ou um túnel)', () => {
    expect(configurar({ APP_ENV: 'development', API_URL: 'http://192.168.0.10:8000' }).apiUrl).toBe('http://192.168.0.10:8000');
  });

  it('em produção a API_URL é IGNORADA (build de loja não aceita URL trocada)', () => {
    const t = ler('vips-fibra');
    expect(configurar({ APP_ENV: 'production', API_URL: 'https://malicioso.exemplo' }).apiUrl).toBe(t.apiUrl.production);
  });

  it('repassa o easProjectId do tenant ao Expo e não inventa um quando o tenant não tem', () => {
    const t = ler('vips-fibra');
    const eas = configurar({ TENANT: 'vips-fibra' }).eas;
    if (t.easProjectId) expect(eas).toEqual({ projectId: t.easProjectId });
    else expect(eas).toBeUndefined();
  });

  it('o easProjectId do tenant, quando existe, é um UUID', () => {
    const t = ler('vips-fibra');
    if (t.easProjectId) expect(t.easProjectId).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/);
  });

  it('com easProjectId no tenant, repassa ao Expo (o eas init não grava em app.config.ts dinâmico)', () => {
    const t = ler('vips-fibra');
    const original = fs.readFileSync(path.join(RAIZ, 'vips-fibra', 'tenant.json'), 'utf8');
    const caminho = path.join(RAIZ, 'vips-fibra', 'tenant.json');
    fs.writeFileSync(caminho, JSON.stringify({ ...t, easProjectId: '00000000-0000-4000-8000-000000000000' }));
    try {
      expect(configurar({ TENANT: 'vips-fibra' }).eas).toEqual({ projectId: '00000000-0000-4000-8000-000000000000' });
    } finally {
      fs.writeFileSync(caminho, original);
    }
  });
});

describe('plugins nativos do chat (T6b)', () => {
  type Plugin = string | [string, Record<string, unknown>];
  function plugins(): Plugin[] {
    process.env.TENANT = 'vips-fibra';
    let p: Plugin[] = [];
    jest.isolateModules(() => {
      // eslint-disable-next-line @typescript-eslint/no-require-imports
      const fabrica = require('../app.config').default as (c: { config: object }) => { plugins: Plugin[] };
      p = fabrica({ config: {} }).plugins;
    });
    return p;
  }
  const opcoes = (p: Plugin[], nome: string) => p.find((x) => Array.isArray(x) && x[0] === nome) as [string, Record<string, unknown>] | undefined;

  it('o plugin de imagens NÃO pode ter microphonePermission: false (bloquearia RECORD_AUDIO e apagaria a descrição do iOS)', () => {
    const o = opcoes(plugins(), 'expo-image-picker')?.[1];
    expect(o).toBeDefined();
    expect(typeof o?.microphonePermission).toBe('string');
    expect(o?.microphonePermission).not.toBe(false);
  });

  it('câmera, fotos e microfone têm texto de permissão em português', () => {
    const p = plugins();
    const img = opcoes(p, 'expo-image-picker')?.[1] ?? {};
    const audio = opcoes(p, 'expo-audio')?.[1] ?? {};
    for (const t of [img.photosPermission, img.cameraPermission, audio.microphonePermission]) {
      expect(typeof t).toBe('string');
      expect((t as string).length).toBeGreaterThan(10);
    }
    expect(p).toContain('expo-document-picker');
  });
});
