/** Contrato da API do BFF (services/bff/app/api/schemas.py). */

export type ContatoOpcao = { id: number; tipo: 'whatsapp' | 'celular' | 'email'; mascarado: string };
export type IniciarSaida = { desafio: string; contatos: ContatoOpcao[] };

export type Notificacao = {
  id: string;
  categoria: string;
  titulo: string;
  corpo: string;
  criada_em: number;
  lida: boolean;
  destino: string;
};
export type Central = { itens: Notificacao[]; nao_lidas: number };
export type Preferencias = Record<string, boolean>;

export type TesteVelocidade = {
  id: string;
  em: number;
  download_mbps: number;
  upload_mbps: number;
  latencia_ms: number;
  jitter_ms: number;
  comodo: string | null;
  sinal_dbm: number | null;
  banda_ghz: number | null;
};

export type Tokens = { access_token: string; refresh_token: string; expira_em: number };

export type Contrato = {
  id: number;
  situacao: 'ativo' | 'suspenso' | 'cancelado' | 'outro';
  plano: string;
  endereco: string | null;
};

export type SessaoSaida = Tokens & { nome: string; contratos: Contrato[] };

export type Fatura = {
  id: number;
  situacao: 'aberta' | 'paga' | 'cancelada';
  valor: string;
  valor_atualizado: string;
  vencimento: string;
  pago_em: string | null;
  linha_digitavel: string | null;
  pdf_url: string | null;
};

/** Aparelho com acesso à conta (RF-008). `id` identifica a sessão; `atual` é o aparelho que está usando o app. */
export type Aparelho = { id: string; nome: string; criado_em: number; ultimo_uso: number; atual: boolean };

export type Pix = { fatura_id: number; copia_e_cola: string; qrcode_imagem: string | null };
export type Conexao = { online: boolean; mensagem: string };

export class ErroApi extends Error {
  constructor(
    public status: number,
    public codigo: string,
  ) {
    super(`${status} ${codigo}`);
  }
}

/** Documentos do contrato (T10, RF-020/021). O app nunca recebe URL: pede por contrato e por `id`. */
export type NotaFiscal = { id: string; numero: number; serie: string; emissao: string; valor: string };
export type DocumentoContrato = { tipo: string; titulo: string; formato: 'pdf' | 'texto' };
export type Documentos = { notas: NotaFiscal[]; contrato: DocumentoContrato[] };
