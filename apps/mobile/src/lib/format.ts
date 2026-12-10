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

/** Mês de emissão: "Dezembro/2026". */
export function mesAno(iso: string): string {
  const [ano, mes] = iso.slice(0, 7).split('-');
  const nome = MESES[Number(mes) - 1] ?? '';
  return `${nome.charAt(0).toUpperCase()}${nome.slice(1)}/${ano}`;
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

/** "Último uso" de um aparelho a partir de timestamps em segundos: "Agora", "Há 5 min", "Ontem", "Há 4 dias" ou a data. */
export function formatarUltimoUso(ultimoUso: number, agora: number = Math.floor(Date.now() / 1000)): string {
  const seg = Math.max(0, agora - ultimoUso);
  if (seg < 60) return 'Agora';
  if (seg < 3600) return `Há ${Math.floor(seg / 60)} min`;
  if (seg < 86400) return `Há ${Math.floor(seg / 3600)} h`;
  if (seg < 2 * 86400) return 'Ontem';
  if (seg < 7 * 86400) return `Há ${Math.floor(seg / 86400)} dias`;
  const d = new Date(ultimoUso * 1000);
  return `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}/${d.getFullYear()}`;
}
