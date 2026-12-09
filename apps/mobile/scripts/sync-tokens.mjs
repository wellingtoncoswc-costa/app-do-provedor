// Copia design/tokens.json (fonte única do design aprovado) para o tema do app.
// Rode após alterar o design: npm run sync-tokens
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const raiz = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const origem = path.resolve(raiz, '../../design/tokens.json');
const destino = path.resolve(raiz, 'src/theme/tokens.json');
fs.copyFileSync(origem, destino);
console.log(`tokens copiados: ${path.relative(raiz, origem)} -> ${path.relative(raiz, destino)}`);
