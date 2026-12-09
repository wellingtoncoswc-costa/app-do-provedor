import {
  type MensagemServidor,
  type EstadoChat,
  horaCurta,
  itensDaLista,
  reduzir,
  rotuloDia,
  textoVisivel,
  ultimoId,
} from './mensagens';

const msg = (id: number, autor: MensagemServidor['autor'], texto: string, criada = '2026-12-09T12:00:00'): MensagemServidor => ({
  id, autor, texto, criada_em: criada, anexos: [],
});
const vazio: EstadoChat = { servidor: [], pendentes: [], carregado: false };

describe('reduzir (estado do chat)', () => {
  it('mescla o histórico sem duplicar e em ordem de id', () => {
    let e = reduzir(vazio, { tipo: 'historico', mensagens: [msg(2, 'ia', 'b'), msg(1, 'cliente', 'a')] });
    e = reduzir(e, { tipo: 'historico', mensagens: [msg(2, 'ia', 'b'), msg(3, 'atendente', 'c')] });
    expect(e.servidor.map((m) => m.id)).toEqual([1, 2, 3]);
    expect(e.carregado).toBe(true);
  });

  it('histórico vazio também marca como carregado', () => {
    expect(reduzir(vazio, { tipo: 'historico', mensagens: [] }).carregado).toBe(true);
  });

  it('ultimoId é 0 sem mensagens e o maior id depois', () => {
    expect(ultimoId([])).toBe(0);
    expect(ultimoId([msg(4, 'ia', 'x'), msg(9, 'ia', 'y')])).toBe(9);
  });

  it('envio otimista: entra como "enviando", sai quando enviado, vira "falhou" quando dá erro', () => {
    let e = reduzir(vazio, { tipo: 'enviar', clientMsgId: 'uuid-1', texto: 'oi', agora: 10 });
    expect(e.pendentes).toEqual([{ clientMsgId: 'uuid-1', texto: 'oi', estado: 'enviando', criadaEm: 10 }]);
    e = reduzir(e, { tipo: 'falhou', clientMsgId: 'uuid-1' });
    expect(e.pendentes[0].estado).toBe('falhou');
    e = reduzir(e, { tipo: 'reenviar', clientMsgId: 'uuid-1' });
    expect(e.pendentes[0].estado).toBe('enviando');
    e = reduzir(e, { tipo: 'enviado', clientMsgId: 'uuid-1' });
    expect(e.pendentes).toEqual([]);
  });

  it('não duplica o pendente se o mesmo client_msg_id for enviado de novo', () => {
    let e = reduzir(vazio, { tipo: 'enviar', clientMsgId: 'u', texto: 'a', agora: 1 });
    e = reduzir(e, { tipo: 'enviar', clientMsgId: 'u', texto: 'a', agora: 2 });
    expect(e.pendentes).toHaveLength(1);
  });

  it('ação sobre um client_msg_id desconhecido não quebra nada', () => {
    const e = reduzir(vazio, { tipo: 'falhou', clientMsgId: 'nao-existe' });
    expect(e).toEqual(vazio);
  });
});

describe('rotuloDia e horaCurta', () => {
  const agora = new Date(2026, 11, 9, 15, 0, 0); // 09/12/2026 local
  it('Hoje, Ontem ou a data', () => {
    expect(rotuloDia('2026-12-09T08:00:00', agora)).toBe('Hoje');
    expect(rotuloDia('2026-12-08T23:59:00', agora)).toBe('Ontem');
    expect(rotuloDia('2026-12-01T10:00:00', agora)).toBe('01/12/2026');
  });
  it('hora curta HH:MM e tolera data ausente ou inválida', () => {
    expect(horaCurta('2026-12-09T08:05:00')).toBe('08:05');
    expect(horaCurta(null)).toBe('');
    expect(horaCurta('isto-nao-e-data')).toBe('');
  });
});

describe('itensDaLista', () => {
  const agora = new Date(2026, 11, 9, 15, 0, 0);
  it('insere um separador de dia quando o dia muda e põe os pendentes no fim', () => {
    const itens = itensDaLista(
      {
        servidor: [msg(1, 'cliente', 'a', '2026-12-08T10:00:00'), msg(2, 'ia', 'b', '2026-12-09T09:00:00'), msg(3, 'ia', 'c', '2026-12-09T09:01:00')],
        pendentes: [{ clientMsgId: 'u', texto: 'novo', estado: 'enviando', criadaEm: 5 }],
        carregado: true,
      },
      agora,
    );
    expect(itens.map((i) => (i.tipo === 'dia' ? `dia:${i.rotulo}` : i.tipo === 'msg' ? `msg:${i.mensagem.id}` : `pend:${i.pendente.texto}`))).toEqual([
      'dia:Ontem', 'msg:1', 'dia:Hoje', 'msg:2', 'msg:3', 'pend:novo',
    ]);
  });

  it('chaves únicas para a lista', () => {
    const itens = itensDaLista({ servidor: [msg(1, 'ia', 'a')], pendentes: [{ clientMsgId: 'u', texto: 'x', estado: 'falhou', criadaEm: 1 }], carregado: true }, agora);
    const chaves = itens.map((i) => i.chave);
    expect(new Set(chaves).size).toBe(chaves.length);
  });
});

describe('textoVisivel (esconde as marcações do servidor quando há anexo)', () => {
  const m = (texto: string, temAnexo: boolean): MensagemServidor => ({
    id: 1, autor: 'cliente', texto, criada_em: null,
    anexos: temAnexo ? [{ indice: 0, tipo: 'image', nome: null, mime: null, tamanho_bytes: null, disponivel: true }] : [],
  });
  it('some "[Imagem]", "[Documento]" e "[Mensagem de voz]" quando existe anexo', () => {
    for (const t of ['[Imagem]', '[Documento]', '[Mensagem de voz]']) expect(textoVisivel(m(t, true))).toBe('');
  });
  it('mantém a legenda e o texto normal, e a marcação se não houver anexo', () => {
    expect(textoVisivel(m('segue minha fatura', true))).toBe('segue minha fatura');
    expect(textoVisivel(m('[Imagem]', false))).toBe('[Imagem]');
    expect(textoVisivel(m('oi', false))).toBe('oi');
  });
});
