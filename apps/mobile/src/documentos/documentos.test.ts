import { MENSAGENS } from '../api/client';
import type { NotaFiscal } from '../api/tipos';
import { mesAno } from '../lib/format';
import { detalheNota, nomeArquivoDocumento, nomeArquivoNota, notasVisiveis, rotuloNota } from './documentos';

const nota = (id: string, numero: number, emissao: string, valor = '99.90'): NotaFiscal => ({ id, numero, serie: 'U', emissao, valor });

describe('notas fiscais na lista', () => {
  it('mostra o mês de emissão por extenso, em português', () => {
    expect(mesAno('2026-12-03')).toBe('Dezembro/2026');
    expect(mesAno('2027-03-01')).toBe('Março/2027');
    expect(rotuloNota(nota('U-4512', 4512, '2026-12-03'))).toBe('Nota fiscal · Dezembro/2026');
  });

  it('mostra número com 6 dígitos e o valor em reais', () => {
    expect(detalheNota(nota('U-4512', 4512, '2026-12-03')).replace(/\s/g, ' ')).toBe('Nº 004512 · R$ 99,90');
    expect(detalheNota(nota('U-1234567', 1234567, '2026-12-03', '1200')).replace(/\s/g, ' ')).toBe('Nº 1234567 · R$ 1.200,00');
  });

  it('mostra só as 2 mais recentes até pedir todas', () => {
    const lista = [nota('U-3', 3, '2026-12-03'), nota('U-2', 2, '2026-11-03'), nota('U-1', 1, '2026-10-03')];
    expect(notasVisiveis(lista, false).map((n) => n.id)).toEqual(['U-3', 'U-2']);
    expect(notasVisiveis(lista, true)).toHaveLength(3);
    expect(notasVisiveis([], false)).toEqual([]);
  });
});

describe('nomes de arquivo no cache (nunca vêm do servidor sem filtro)', () => {
  it('nota: só letras, números e hífen', () => {
    expect(nomeArquivoNota('U-4512')).toBe('nota-U-4512.pdf');
    expect(nomeArquivoNota('../../etc/passwd')).toBe('nota-etcpasswd.pdf');
    expect(nomeArquivoNota('U-4512\n; rm -rf')).toBe('nota-U-4512rm-rf.pdf');
  });

  it('documento do contrato: só tipos da lista fechada, senão erro', () => {
    expect(nomeArquivoDocumento('contrato')).toBe('doc-contrato.pdf');
    expect(nomeArquivoDocumento('termocomodato')).toBe('doc-termocomodato.pdf');
    expect(() => nomeArquivoDocumento('../x')).toThrow();
    expect(() => nomeArquivoDocumento('cancelamento')).toThrow();
  });
});

describe('mensagens de erro de documentos', () => {
  it('têm texto próprio em português', () => {
    for (const c of ['DOCUMENTO_INDISPONIVEL', 'DOCUMENTO_NAO_ENCONTRADO', 'LIMITE_DE_DOCUMENTOS']) {
      expect(MENSAGENS[c]).toBeTruthy();
      expect(MENSAGENS[c]).not.toMatch(/http|CPF|\d{6}/);
    }
  });
});
