import { iniciarAoVivo } from './aoVivo';
import type { Leitor } from './lerSinal';

const leitor = (o: Partial<Leitor> = {}): Leitor => ({
  plataforma: 'android',
  permitir: async () => true,
  sinal: async () => -58,
  frequencia: async () => 5180,
  ...o,
});

beforeEach(() => jest.useFakeTimers());
afterEach(() => jest.useRealTimers());

describe('iniciarAoVivo', () => {
  it('lê na hora e depois a cada intervalo', async () => {
    const aoLer = jest.fn();
    const parar = iniciarAoVivo(leitor(), aoLer, 1000);
    await jest.advanceTimersByTimeAsync(0);
    expect(aoLer).toHaveBeenCalledTimes(1);
    expect(aoLer).toHaveBeenLastCalledWith({ sinalDbm: -58, frequenciaMhz: 5180 });
    await jest.advanceTimersByTimeAsync(2000);
    expect(aoLer).toHaveBeenCalledTimes(3);
    parar();
  });

  it('parar interrompe as leituras', async () => {
    const aoLer = jest.fn();
    const parar = iniciarAoVivo(leitor(), aoLer, 1000);
    await jest.advanceTimersByTimeAsync(1000);
    parar();
    const antes = aoLer.mock.calls.length;
    await jest.advanceTimersByTimeAsync(5000);
    expect(aoLer).toHaveBeenCalledTimes(antes);
  });

  it('parar antes da primeira leitura terminar não entrega nada nem deixa timer', async () => {
    const aoLer = jest.fn();
    const parar = iniciarAoVivo(leitor(), aoLer, 1000);
    parar();
    await jest.advanceTimersByTimeAsync(5000);
    expect(aoLer).not.toHaveBeenCalled();
    expect(jest.getTimerCount()).toBe(0);
  });

  it('se a primeira leitura falha, avisa uma vez e não fica tentando (evita pedir a permissão a cada segundo)', async () => {
    const aoLer = jest.fn();
    iniciarAoVivo(leitor({ permitir: async () => false }), aoLer, 1000);
    await jest.advanceTimersByTimeAsync(5000);
    expect(aoLer).toHaveBeenCalledTimes(1);
    expect(aoLer).toHaveBeenCalledWith(undefined);
  });
});
