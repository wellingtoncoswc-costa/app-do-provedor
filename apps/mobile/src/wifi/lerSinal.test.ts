import { lerSinal, type Leitor } from './lerSinal';

const leitor = (o: Partial<Leitor> = {}): Leitor => ({
  plataforma: 'android',
  permitir: async () => true,
  sinal: async () => -58,
  frequencia: async () => 5180,
  ...o,
});

describe('lerSinal', () => {
  it('lê sinal e frequência no Android', async () => {
    expect(await lerSinal(leitor())).toEqual({ sinalDbm: -58, frequenciaMhz: 5180 });
  });

  it('no iPhone não lê nada', async () => {
    const sinal = jest.fn();
    expect(await lerSinal(leitor({ plataforma: 'ios', sinal }))).toBeUndefined();
    expect(sinal).not.toHaveBeenCalled();
  });

  it('permissão negada devolve undefined', async () => {
    expect(await lerSinal(leitor({ permitir: async () => false }))).toBeUndefined();
  });

  it('erro do módulo (localização desligada, sem Wi-Fi) devolve undefined', async () => {
    expect(await lerSinal(leitor({ sinal: async () => { throw new Error('locationServicesOff'); } }))).toBeUndefined();
  });

  it('leitura fora do intervalo válido é descartada', async () => {
    expect(await lerSinal(leitor({ sinal: async () => 0 }))).toBeUndefined(); // o Android devolve valor inválido sem Wi-Fi
    expect(await lerSinal(leitor({ sinal: async () => -127 }))).toBeUndefined();
    expect(await lerSinal(leitor({ frequencia: async () => 0 }))).toBeUndefined();
  });
});
