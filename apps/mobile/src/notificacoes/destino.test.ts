import { destinoDaNotificacao, quando, rotaDoDestino } from './destino';

describe('destino', () => {
  it('aceita só os destinos conhecidos', () => {
    expect(destinoDaNotificacao({ destino: 'fatura', id: 'a' })).toBe('fatura');
    expect(destinoDaNotificacao({ destino: 'suporte' })).toBe('suporte');
    expect(destinoDaNotificacao({ destino: 'http://evil' })).toBe('notificacoes');
    expect(destinoDaNotificacao(undefined)).toBe('notificacoes');
    expect(destinoDaNotificacao({ destino: 42 })).toBe('notificacoes');
  });

  it('mapeia o destino para a rota do app', () => {
    expect(rotaDoDestino('fatura')).toBe('/faturas');
    expect(rotaDoDestino('suporte')).toBe('/suporte');
    expect(rotaDoDestino('notificacoes')).toBe('/notificacoes');
  });
});

describe('quando', () => {
  const agora = new Date('2027-01-10T12:00:00-03:00').getTime();
  it('formata a idade da notificação', () => {
    expect(quando(agora / 1000 - 30, agora)).toBe('agora');
    expect(quando(agora / 1000 - 5 * 60, agora)).toBe('há 5 min');
    expect(quando(agora / 1000 - 3 * 3600, agora)).toBe('há 3 h');
    expect(quando(agora / 1000 - 2 * 86400, agora)).toBe('há 2 d');
    expect(quando(agora / 1000 - 40 * 86400, agora)).toMatch(/^\d{2}\/\d{2}$/);
  });
});
