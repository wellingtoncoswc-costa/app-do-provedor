import Svg, { Circle, Path, Rect } from 'react-native-svg';

export type NomeIcone =
  | 'inicio' | 'faturas' | 'suporte' | 'wifi' | 'conta' | 'voltar' | 'sino' | 'pix' | 'cartao'
  | 'clipe' | 'microfone' | 'cadeado' | 'velocidade' | 'documento' | 'copiar' | 'seta' | 'abaixo' | 'local' | 'alerta' | 'ok';

const caminhos: Record<NomeIcone, React.ReactNode> = {
  inicio: <Path d="M3 11l9-8 9 8v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z" />,
  faturas: <><Path d="M6 2h12v20l-3-2-3 2-3-2-3 2z" /><Path d="M9 7h6M9 11h6M9 15h4" /></>,
  suporte: <Path d="M21 12a8 8 0 0 1-11.6 7.1L4 21l1.9-5.4A8 8 0 1 1 21 12z" />,
  wifi: <><Path d="M2 8.5a15 15 0 0 1 20 0M5 12a10 10 0 0 1 14 0M8.5 15.5a5 5 0 0 1 7 0" /><Circle cx="12" cy="19" r="1" /></>,
  conta: <><Circle cx="12" cy="8" r="4" /><Path d="M4 21a8 8 0 0 1 16 0" /></>,
  voltar: <Path d="M15 18l-6-6 6-6" />,
  sino: <><Path d="M6 8a6 6 0 0 1 12 0c0 7 3 8 3 8H3s3-1 3-8" /><Path d="M10 20a2 2 0 0 0 4 0" /></>,
  pix: <><Path d="M12 3l9 9-9 9-9-9z" /><Path d="M8 12h8" /></>,
  cartao: <><Rect x="3" y="5" width="18" height="14" rx="2" /><Path d="M3 10h18" /></>,
  clipe: <Path d="M21 11.5l-8.6 8.6a5 5 0 0 1-7.1-7.1l8.6-8.6a3.3 3.3 0 0 1 4.7 4.7l-8.6 8.6a1.7 1.7 0 0 1-2.4-2.4l7.9-7.9" />,
  microfone: <><Rect x="9" y="3" width="6" height="11" rx="3" /><Path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></>,
  cadeado: <><Rect x="5" y="11" width="14" height="10" rx="2" /><Path d="M8 11V7a4 4 0 0 1 8 0v4" /></>,
  velocidade: <><Path d="M4 18a9 9 0 1 1 16 0" /><Path d="M12 14l4-5" /></>,
  documento: <><Path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" /><Path d="M14 3v5h5M9 13h6M9 17h4" /></>,
  copiar: <><Rect x="9" y="9" width="12" height="12" rx="2" /><Path d="M5 15V5a2 2 0 0 1 2-2h10" /></>,
  seta: <Path d="M9 6l6 6-6 6" />,
  abaixo: <Path d="M6 9l6 6 6-6" />,
  local: <><Path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z" /><Circle cx="12" cy="10" r="2.5" /></>,
  alerta: <><Circle cx="12" cy="12" r="9" /><Path d="M12 7v6M12 16h.01" /></>,
  ok: <><Circle cx="12" cy="12" r="9" /><Path d="M8 12l3 3 5-6" /></>,
};

export function Icone({ nome, cor, tamanho = 24 }: { nome: NomeIcone; cor: string; tamanho?: number }) {
  return (
    <Svg
      width={tamanho}
      height={tamanho}
      viewBox="0 0 24 24"
      fill="none"
      stroke={cor}
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      accessible={false}
    >
      {caminhos[nome]}
    </Svg>
  );
}
