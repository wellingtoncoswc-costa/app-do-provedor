import {
  DURACAO_MAX_AUDIO_S,
  MAX_BYTES,
  MAX_BYTES_AUDIO,
  formatarDuracao,
  formatarTamanho,
  montarArquivoLocal,
  nomeSeguro,
  rotuloAnexo,
  validarAnexoLocal,
} from './anexos';
import { ESTADO_INICIAL, reduzir, type MensagemServidor } from './mensagens';

const ok = (r: ReturnType<typeof validarAnexoLocal>) => (r.ok ? r.categoria : `recusado:${r.motivo}`);

describe('validarAnexoLocal (RN-51)', () => {
  it.each([
    ['image/jpeg', 'image'], ['image/png', 'image'], ['image/webp', 'image'],
    ['application/pdf', 'document'], ['audio/mp4', 'audio'], ['audio/x-m4a', 'audio'], ['audio/aac', 'audio'], ['audio/ogg', 'audio'],
  ])('aceita %s como %s', (mime, categoria) => {
    expect(ok(validarAnexoLocal({ mime, bytes: 1000 }))).toBe(categoria);
  });

  it.each([
    ['image/heic'], ['image/heif'], ['image/gif'], ['image/svg+xml'], ['video/mp4'], ['text/html'],
    ['application/zip'], ['application/msword'], ['application/octet-stream'], [''], [null], [undefined],
  ])('recusa o tipo %s (o servidor também recusa pelos bytes)', (mime) => {
    expect(ok(validarAnexoLocal({ mime: mime as string | null | undefined, bytes: 1000 }))).toBe('recusado:tipo');
  });

  it('o tipo é pelo MIME, nunca pelo nome: .jpg com MIME de HTML é recusado', () => {
    expect(ok(validarAnexoLocal({ mime: 'text/html', bytes: 10, nome: 'foto.jpg' }))).toBe('recusado:tipo');
  });

  it('limite de 10 MB para imagem e PDF, 5 MB para áudio (no limite passa, um byte a mais não)', () => {
    expect(ok(validarAnexoLocal({ mime: 'application/pdf', bytes: MAX_BYTES }))).toBe('document');
    expect(ok(validarAnexoLocal({ mime: 'application/pdf', bytes: MAX_BYTES + 1 }))).toBe('recusado:grande');
    expect(ok(validarAnexoLocal({ mime: 'image/jpeg', bytes: MAX_BYTES + 1 }))).toBe('recusado:grande');
    expect(ok(validarAnexoLocal({ mime: 'audio/mp4', bytes: MAX_BYTES_AUDIO }))).toBe('audio');
    expect(ok(validarAnexoLocal({ mime: 'audio/mp4', bytes: MAX_BYTES_AUDIO + 1 }))).toBe('recusado:grande');
  });

  it('áudio de até 3 minutos; 3:01 é recusado', () => {
    expect(DURACAO_MAX_AUDIO_S).toBe(180);
    expect(ok(validarAnexoLocal({ mime: 'audio/mp4', bytes: 1000, duracaoS: 180 }))).toBe('audio');
    expect(ok(validarAnexoLocal({ mime: 'audio/mp4', bytes: 1000, duracaoS: 181 }))).toBe('recusado:longo');
  });

  it('arquivo vazio ou de tamanho desconhecido (0/negativo) é recusado, mas tamanho ausente passa para o servidor decidir', () => {
    expect(ok(validarAnexoLocal({ mime: 'image/jpeg', bytes: 0 }))).toBe('recusado:vazio');
    expect(ok(validarAnexoLocal({ mime: 'image/jpeg', bytes: -5 }))).toBe('recusado:vazio');
    expect(ok(validarAnexoLocal({ mime: 'image/jpeg' }))).toBe('image');
  });

  it('o motivo da recusa vem com uma mensagem em português para o usuário', () => {
    const r = validarAnexoLocal({ mime: 'image/gif', bytes: 10 });
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.mensagem).toMatch(/formato|tipo|imagem|PDF/i);
  });
});

describe('formatação', () => {
  it('tamanho legível', () => {
    expect(formatarTamanho(0)).toBe('0 B');
    expect(formatarTamanho(512)).toBe('512 B');
    expect(formatarTamanho(1536)).toBe('1,5 KB');
    expect(formatarTamanho(5 * 1024 * 1024)).toBe('5,0 MB');
    expect(formatarTamanho(null)).toBe('');
    expect(formatarTamanho(undefined)).toBe('');
  });

  it('duração m:ss', () => {
    expect(formatarDuracao(0)).toBe('0:00');
    expect(formatarDuracao(5)).toBe('0:05');
    expect(formatarDuracao(65)).toBe('1:05');
    expect(formatarDuracao(180)).toBe('3:00');
    expect(formatarDuracao(-3)).toBe('0:00');
  });

  it('nomeSeguro tira caminho e caracteres estranhos e limita o tamanho', () => {
    expect(nomeSeguro('../../etc/passwd')).toBe('passwd');
    expect(nomeSeguro('C:\\fotos\\viagem 1.JPG')).toBe('viagem 1.JPG');
    expect(nomeSeguro('a<b>c?.pdf')).toBe('a_b_c_.pdf');
    expect(nomeSeguro('')).toBe('arquivo');
    expect(nomeSeguro(null)).toBe('arquivo');
    expect(nomeSeguro('x'.repeat(300) + '.jpg').length).toBeLessThanOrEqual(80);
  });

  it('rótulo do anexo por tipo, com o nome quando há', () => {
    expect(rotuloAnexo({ tipo: 'image', nome: 'foto.jpg' })).toBe('Foto');
    expect(rotuloAnexo({ tipo: 'document', nome: 'fatura.pdf' })).toBe('fatura.pdf');
    expect(rotuloAnexo({ tipo: 'audio', nome: null })).toBe('Mensagem de voz');
    expect(rotuloAnexo({ tipo: 'pix', nome: 'PIX' })).toBe('PIX');
    expect(rotuloAnexo({ tipo: 'video', nome: null })).toBe('Anexo');
  });
});

describe('estado do envio com anexo', () => {
  const arquivo = { uri: 'file:///cache/foto.jpg', nome: 'foto.jpg', mime: 'image/jpeg', categoria: 'image' as const, bytes: 1234 };

  it('o pendente guarda o arquivo para o reenvio usar o MESMO client_msg_id e o mesmo arquivo', () => {
    let e = reduzir(ESTADO_INICIAL, { tipo: 'enviar', clientMsgId: 'uuid-1', texto: 'minha foto', agora: 1, anexo: arquivo });
    expect(e.pendentes[0]).toMatchObject({ clientMsgId: 'uuid-1', texto: 'minha foto', estado: 'enviando', anexo: arquivo });
    e = reduzir(e, { tipo: 'falhou', clientMsgId: 'uuid-1' });
    expect(e.pendentes[0].anexo).toEqual(arquivo);
    e = reduzir(e, { tipo: 'reenviar', clientMsgId: 'uuid-1' });
    expect(e.pendentes[0]).toMatchObject({ estado: 'enviando', anexo: arquivo });
    e = reduzir(e, { tipo: 'enviado', clientMsgId: 'uuid-1' });
    expect(e.pendentes).toEqual([]);
  });

  it('mensagem de texto continua sem anexo', () => {
    const e = reduzir(ESTADO_INICIAL, { tipo: 'enviar', clientMsgId: 'u', texto: 'oi', agora: 1 });
    expect(e.pendentes[0].anexo).toBeUndefined();
  });

  it('o contrato do histórico traz indice/tipo/nome/mime/tamanho_bytes/disponivel', () => {
    const m: MensagemServidor = {
      id: 1, autor: 'atendente', texto: '', criada_em: null,
      anexos: [{ indice: 0, tipo: 'document', nome: 'fatura.pdf', mime: 'application/pdf', tamanho_bytes: 10, disponivel: true }],
    };
    expect(reduzir(ESTADO_INICIAL, { tipo: 'historico', mensagens: [m] }).servidor[0].anexos[0].disponivel).toBe(true);
  });
});

describe('montarArquivoLocal (resultado dos seletores do sistema)', () => {
  it('foto JPEG do seletor vira arquivo local válido, com nome e tamanho', () => {
    const r = montarArquivoLocal({ uri: 'file:///cache/ImagePicker/abc.jpg', fileName: 'IMG_0001.jpg', mimeType: 'image/jpeg', fileSize: 2048 });
    expect(r).toEqual({ ok: true, arquivo: { uri: 'file:///cache/ImagePicker/abc.jpg', nome: 'IMG_0001.jpg', mime: 'image/jpeg', categoria: 'image', bytes: 2048 } });
  });

  it('sem o MIME, deriva do tipo pela extensão do arquivo', () => {
    const r = montarArquivoLocal({ uri: 'file:///cache/x/foto.PNG', mimeType: null, fileSize: 10 });
    expect(r.ok && r.arquivo.mime).toBe('image/png');
    const pdf = montarArquivoLocal({ uri: 'file:///cache/x/fatura.pdf', mimeType: undefined });
    expect(pdf.ok && pdf.arquivo.categoria).toBe('document');
  });

  it('HEIC (padrão do iPhone) é recusado com a mensagem de formato, não enviado', () => {
    const r = montarArquivoLocal({ uri: 'file:///cache/x/foto.heic', fileName: 'foto.heic', mimeType: 'image/heic', fileSize: 10 });
    expect(r.ok).toBe(false);
  });

  it('usa o nome-base da uri quando o sistema não dá o nome, e sanea o que vier', () => {
    const r = montarArquivoLocal({ uri: 'file:///cache/x/..%2Fevil.jpg', fileName: '../../etc/x<y>.jpg', mimeType: 'image/jpeg', fileSize: 1 });
    expect(r.ok && r.arquivo.nome).toBe('x_y_.jpg');
    const semNome = montarArquivoLocal({ uri: 'file:///cache/x/relatorio.pdf', mimeType: 'application/pdf' });
    expect(semNome.ok && semNome.arquivo.nome).toBe('relatorio.pdf');
  });

  it('recusa arquivo grande demais e extensão desconhecida sem MIME', () => {
    expect(montarArquivoLocal({ uri: 'file:///a.pdf', mimeType: 'application/pdf', fileSize: MAX_BYTES + 1 }).ok).toBe(false);
    expect(montarArquivoLocal({ uri: 'file:///a.exe', mimeType: null }).ok).toBe(false);
    expect(montarArquivoLocal({ uri: 'file:///sem-extensao', mimeType: undefined }).ok).toBe(false);
  });
});
