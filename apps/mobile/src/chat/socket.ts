/**
 * Conexão em tempo real do chat (RF-050). Autentica no PRIMEIRO frame (o token na URL iria para logs) e só recebe
 * sinais "nova_mensagem": o texto vem sempre do histórico. Reconecta sozinha (espera 1 s, 2 s, 4 s... até 30 s).
 */

export type EstadoSocket = 'conectando' | 'conectado' | 'reconectando' | 'indisponivel' | 'parado';

export interface WebSocketLike {
  send(dados: string): void;
  close(): void;
  onopen: (() => void) | null;
  onmessage: ((e: { data: string }) => void) | null;
  onclose: ((e: { code: number }) => void) | null;
  onerror: (() => void) | null;
}

type Opcoes = {
  url: string;
  obterToken: () => Promise<string | null>;
  /** Renova o access token (refresh). `false` = a sessão acabou. */
  renovar: () => Promise<boolean>;
  aoPronto: () => void;
  aoNova: () => void;
  aoEstado: (e: EstadoSocket) => void;
  criarWebSocket?: (url: string) => WebSocketLike;
  aleatorio?: () => number;
};

const PING_MS = 25_000;
const ESPERA_BASE_MS = 1_000;
const ESPERA_MAX_MS = 30_000;
const MAX_4401_SEGUIDOS = 3;

export function montarUrlWs(base: string, tenant: string): string {
  return `${base.replace(/\/+$/, '').replace(/^http(s?):/, 'ws$1:')}/v1/chat/ws?tenant=${encodeURIComponent(tenant)}`;
}

export class ChatSocket {
  private ws: WebSocketLike | null = null;
  private ativo = false;
  private estado: EstadoSocket | null = null;
  private tentativas = 0;
  private falhas4401 = 0;
  private timerReconexao: ReturnType<typeof setTimeout> | null = null;
  private timerPing: ReturnType<typeof setInterval> | null = null;

  constructor(private readonly o: Opcoes) {}

  private mudar(e: EstadoSocket) {
    if (this.estado === e) return;
    this.estado = e;
    this.o.aoEstado(e);
  }

  iniciar(): void {
    if (this.ativo) return;
    this.ativo = true;
    this.tentativas = 0;
    this.falhas4401 = 0;
    this.mudar('conectando');
    this.abrir();
  }

  parar(): void {
    this.ativo = false;
    this.limpar();
    this.mudar('parado');
  }

  private limpar() {
    if (this.timerReconexao) clearTimeout(this.timerReconexao);
    if (this.timerPing) clearInterval(this.timerPing);
    this.timerReconexao = this.timerPing = null;
    const ws = this.ws;
    this.ws = null;
    if (ws) {
      ws.onopen = ws.onmessage = ws.onclose = ws.onerror = null;
      ws.close();
    }
  }

  private abrir() {
    const criar = this.o.criarWebSocket ?? ((u: string) => new WebSocket(u) as unknown as WebSocketLike);
    const ws = criar(this.o.url);
    this.ws = ws;
    ws.onopen = () => void this.autenticar(ws);
    ws.onmessage = (e) => this.aoMensagem(e.data);
    ws.onclose = (e) => this.aoFechar(ws, e.code);
    ws.onerror = () => undefined; // o close que vem em seguida trata a queda
  }

  private async autenticar(ws: WebSocketLike) {
    const token = await this.o.obterToken();
    if (this.ws !== ws) return;
    if (!token) {
      this.limpar();
      void this.sessaoVencida();
      return;
    }
    ws.send(JSON.stringify({ tipo: 'auth', token }));
  }

  private aoMensagem(dados: string) {
    let m: { tipo?: string };
    try {
      m = JSON.parse(dados) as { tipo?: string };
    } catch {
      return; // lixo no canal não derruba a conexão
    }
    if (m.tipo === 'pronto') {
      this.tentativas = 0;
      this.falhas4401 = 0;
      this.mudar('conectado');
      this.timerPing ??= setInterval(() => this.ws?.send(JSON.stringify({ tipo: 'ping' })), PING_MS);
      this.o.aoPronto();
    } else if (m.tipo === 'nova_mensagem') {
      this.o.aoNova();
    }
  }

  private aoFechar(ws: WebSocketLike, code: number) {
    if (this.ws !== ws || !this.ativo) return;
    this.limpar();
    if (code === 4403) {
      this.ativo = false; // fora do piloto ou chat desligado: não adianta insistir
      this.mudar('indisponivel');
    } else if (code === 4401) {
      void this.sessaoVencida();
    } else {
      this.mudar('reconectando');
      const espera = Math.min(ESPERA_MAX_MS, ESPERA_BASE_MS * 2 ** this.tentativas) + Math.floor((this.o.aleatorio ?? Math.random)() * 250);
      this.tentativas += 1;
      this.timerReconexao = setTimeout(() => this.ativo && this.abrir(), espera);
    }
  }

  /** Token vencido (4401): renova e reconecta na hora; se a renovação falha ou se repete demais, para. */
  private async sessaoVencida() {
    this.falhas4401 += 1;
    if (this.falhas4401 >= MAX_4401_SEGUIDOS) return this.desistir();
    const ok = await this.o.renovar();
    if (!this.ativo) return;
    if (ok) this.abrir();
    else this.desistir();
  }

  private desistir() {
    this.ativo = false;
    this.limpar();
    this.mudar('parado');
  }
}
