const moeda = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });

export function formatarMoeda(valor: number | string): string {
  return moeda.format(typeof valor === 'string' ? Number(valor) : valor);
}

/** "2027-01-10" -> "10/01/2027" (sem fuso: a data vem do ERP como dia de calendário). */
export function formatarData(iso: string, comAno = true): string {
  const [ano, mes, dia] = iso.slice(0, 10).split('-');
  return comAno ? `${dia}/${mes}/${ano}` : `${dia}/${mes}`;
}

const MESES = [
  'janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho',
  'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro',
];

/** Rótulo da fatura pelo mês de vencimento: "Janeiro de 2027". */
export function mesReferencia(iso: string): string {
  const [ano, mes] = iso.slice(0, 7).split('-');
  const nome = MESES[Number(mes) - 1] ?? '';
  return `${nome.charAt(0).toUpperCase()}${nome.slice(1)} de ${ano}`;
}

/** Máscara progressiva de CPF (11 dígitos) ou CNPJ (14 dígitos). */
export function mascararDocumento(texto: string): string {
  const d = texto.replace(/\D/g, '').slice(0, 14);
  if (d.length <= 11) {
    return d
      .replace(/^(\d{3})(\d)/, '$1.$2')
      .replace(/^(\d{3})\.(\d{3})(\d)/, '$1.$2.$3')
      .replace(/\.(\d{3})(\d{1,2})$/, '.$1-$2');
  }
  return d
    .replace(/^(\d{2})(\d)/, '$1.$2')
    .replace(/^(\d{2})\.(\d{3})(\d)/, '$1.$2.$3')
    .replace(/\.(\d{3})(\d)/, '.$1/$2')
    .replace(/(\d{4})(\d{1,2})$/, '$1-$2');
}

export function documentoCompleto(texto: string): boolean {
  const n = texto.replace(/\D/g, '').length;
  return n === 11 || n === 14;
}
