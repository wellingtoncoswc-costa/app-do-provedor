import { ChatSocket, type EstadoSocket, type WebSocketLike, montarUrlWs } from './socket';

class FakeWS implements WebSocketLike {
  static todos: FakeWS[] = [];
  enviados: string[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((e: { data: string }) => void) | null = null;
  onclose: ((e: { code: number }) => void) | null = null;
  onerror: (() => void) | null = null;
  fechado = false;
  constructor(public url: string) {
    FakeWS.todos.push(this);
  }
  send(d: string) { this.enviados.push(d); }
  close() { this.fechado = true; }
  // helpers de teste
  abrir() { this.onopen?.(); }
  receber(o: object) { this.onmessage?.({ data: JSON.stringify(o) }); }
  cair(code: number) { this.onclose?.({ code }); }
}

function montar(extra: Partial<ConstructorParameters<typeof ChatSocket>[0]> = {}) {
  const estados: EstadoSocket[] = [];
  const eventos = { pronto: 0, nova: 0 };
  const s = new ChatSocket({
    url: 'wss://api/v1/chat/ws?tenant=t',
    obterToken: async () => 'tok',
    renovar: async () => true,
    aoPronto: () => { eventos.pronto += 1; },
    aoNova: () => { eventos.nova += 1; },
    aoEstado: (e) => estados.push(e),
    criarWebSocket: (u) => new FakeWS(u),
    aleatorio: () => 0, // sem jitter nos testes
    ...extra,
  });
  return { s, estados, eventos };
}
const ultimo = () => FakeWS.todos[FakeWS.todos.length - 1];
const tick = async () => { await Promise.resolve(); await Promise.resolve(); await Promise.resolve(); };

beforeEach(() => { FakeWS.todos = []; jest.useFakeTimers(); });
afterEach(() => { jest.useRealTimers(); });

describe('montarUrlWs', () => {
  it('troca https por wss e http por ws, sem barra dupla, com o tenant', () => {
    expect(montarUrlWs('https://api-app.vipsfibra.com.br', 'vips-fibra')).toBe('wss://api-app.vipsfibra.com.br/v1/chat/ws?tenant=vips-fibra');
    expect(montarUrlWs('http://192.168.0.10:8000/', 'a b')).toBe('ws://192.168.0.10:8000/v1/chat/ws?tenant=a%20b');
  });
});

describe('ChatSocket', () => {
  it('autentica no PRIMEIRO frame (token fora da URL) e fica conectado ao receber "pronto"', async () => {
    const { s, estados, eventos } = montar();
    s.iniciar();
    expect(ultimo().url).not.toContain('tok');
    ultimo().abrir(); await tick();
    expect(JSON.parse(ultimo().enviados[0])).toEqual({ tipo: 'auth', token: 'tok' });
    ultimo().receber({ tipo: 'pronto' });
    expect(estados).toEqual(['conectando', 'conectado']);
    expect(eventos.pronto).toBe(1);
  });

  it('repassa "nova_mensagem" ao app', async () => {
    const { s, eventos } = montar();
    s.iniciar(); ultimo().abrir(); await tick(); ultimo().receber({ tipo: 'pronto' });
    ultimo().receber({ tipo: 'nova_mensagem' });
    ultimo().receber({ tipo: 'nova_mensagem' });
    expect(eventos.nova).toBe(2);
  });

  it('manda ping a cada 25 s para manter a conexão viva', async () => {
    const { s } = montar();
    s.iniciar(); ultimo().abrir(); await tick(); ultimo().receber({ tipo: 'pronto' });
    jest.advanceTimersByTime(25_000);
    expect(ultimo().enviados.map((x) => JSON.parse(x).tipo)).toEqual(['auth', 'ping']);
  });

  it('queda de rede: reconecta com espera crescente (1 s, 2 s, 4 s) e zera ao conectar', async () => {
    const { s, estados } = montar();
    s.iniciar(); ultimo().abrir(); await tick(); ultimo().receber({ tipo: 'pronto' });
    ultimo().cair(1006);
    expect(estados[estados.length - 1]).toBe('reconectando');
    expect(FakeWS.todos).toHaveLength(1);
    jest.advanceTimersByTime(999); expect(FakeWS.todos).toHaveLength(1);
    jest.advanceTimersByTime(1); expect(FakeWS.todos).toHaveLength(2);
    ultimo().cair(1006); jest.advanceTimersByTime(2_000); expect(FakeWS.todos).toHaveLength(3);
    ultimo().cair(1006); jest.advanceTimersByTime(4_000); expect(FakeWS.todos).toHaveLength(4);
    ultimo().abrir(); await tick(); ultimo().receber({ tipo: 'pronto' }); // conectou: backoff zera
    ultimo().cair(1006); jest.advanceTimersByTime(1_000); expect(FakeWS.todos).toHaveLength(5);
  });

  it('a espera nunca passa de 30 s', async () => {
    const { s } = montar();
    s.iniciar();
    for (let i = 0; i < 8; i += 1) { ultimo().cair(1006); jest.advanceTimersByTime(30_000); }
    const antes = FakeWS.todos.length;
    ultimo().cair(1006);
    jest.advanceTimersByTime(29_999); expect(FakeWS.todos).toHaveLength(antes);
    jest.advanceTimersByTime(1); expect(FakeWS.todos).toHaveLength(antes + 1);
  });

  it('4401 (token vencido): renova a sessão e reconecta na hora, sem esperar', async () => {
    const renovar = jest.fn(async () => true);
    const { s } = montar({ renovar });
    s.iniciar(); ultimo().abrir(); await tick(); ultimo().receber({ tipo: 'pronto' });
    ultimo().cair(4401); await tick();
    expect(renovar).toHaveBeenCalledTimes(1);
    expect(FakeWS.todos).toHaveLength(2);
  });

  it('4401 com a renovação falhando: para (a sessão acabou) e não fica em laço', async () => {
    const { s, estados } = montar({ renovar: async () => false });
    s.iniciar(); ultimo().cair(4401); await tick();
    jest.advanceTimersByTime(120_000);
    expect(FakeWS.todos).toHaveLength(1);
    expect(estados[estados.length - 1]).toBe('parado');
  });

  it('4401 repetido mesmo com renovação ok: desiste depois de 3 tentativas seguidas', async () => {
    const { s, estados } = montar();
    s.iniciar();
    for (let i = 0; i < 6; i += 1) { ultimo().cair(4401); await tick(); jest.advanceTimersByTime(60_000); }
    expect(FakeWS.todos.length).toBeLessThanOrEqual(4);
    expect(estados[estados.length - 1]).toBe('parado');
  });

  it('4403 (fora do piloto/chat desligado): vira "indisponivel" e NÃO reconecta', async () => {
    const { s, estados } = montar();
    s.iniciar(); ultimo().abrir(); await tick(); ultimo().cair(4403);
    jest.advanceTimersByTime(300_000);
    expect(FakeWS.todos).toHaveLength(1);
    expect(estados[estados.length - 1]).toBe('indisponivel');
  });

  it('sem token disponível: fecha e trata como sessão inválida', async () => {
    const { s, estados } = montar({ obterToken: async () => null, renovar: async () => false });
    s.iniciar(); ultimo().abrir(); await tick(); await tick();
    expect(ultimo().fechado).toBe(true);
    expect(estados[estados.length - 1]).toBe('parado');
  });

  it('parar() fecha o socket, cancela timers e nunca mais reconecta', async () => {
    const { s, estados } = montar();
    s.iniciar(); ultimo().abrir(); await tick(); ultimo().receber({ tipo: 'pronto' });
    s.parar();
    expect(ultimo().fechado).toBe(true);
    ultimo().cair(1006);
    jest.advanceTimersByTime(300_000);
    expect(FakeWS.todos).toHaveLength(1);
    expect(estados[estados.length - 1]).toBe('parado');
  });

  it('iniciar() duas vezes não abre duas conexões', () => {
    const { s } = montar();
    s.iniciar(); s.iniciar();
    expect(FakeWS.todos).toHaveLength(1);
  });

  it('mensagem que não é JSON não derruba a conexão', async () => {
    const { s, eventos } = montar();
    s.iniciar(); ultimo().abrir(); await tick();
    expect(() => ultimo().onmessage?.({ data: 'lixo{' })).not.toThrow();
    ultimo().receber({ tipo: 'pronto' });
    expect(eventos.pronto).toBe(1);
  });
});
