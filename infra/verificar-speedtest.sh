#!/usr/bin/env bash
# Confirma que o servidor de teste de velocidade está pronto para o app (T8). Uso: infra/verificar-speedtest.sh [URL-base]
# Padrão: https://teste.vipsfibra.com.br/speedtest . Sai com código 1 se algo falhar.
set -u
BASE="${1:-https://teste.vipsfibra.com.br/speedtest}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
falhas=0
ok()   { printf '  [ok]    %s\n' "$1"; }
erro() { printf '  [FALHA] %s\n' "$1"; falhas=$((falhas + 1)); }

echo "Servidor de teste: $BASE"
host=$(printf '%s' "$BASE" | sed -E 's#^https?://([^/:]+).*#\1#')

# 1) certificado válido para o nome (o app recusa certificado vencido ou de outro nome)
if curl -sS -m 10 -o /dev/null "$BASE/latency.txt" 2>"$TMP/erro.txt"; then
  ok "certificado e nome válidos ($host)"
else
  erro "TLS/rede: $(tr -d '\n' <"$TMP/erro.txt")"
fi
fim=$(echo | openssl s_client -connect "$host:443" -servername "$host" 2>/dev/null | openssl x509 -noout -enddate 2>/dev/null | cut -d= -f2)
[ -n "$fim" ] && echo "         certificado vence em: $fim"

# Daqui em diante, -k: mede os arquivos mesmo com certificado ruim, para separar "certificado" de "servidor fora".
C="curl -sSk -m 15"

# 2) latency.txt
corpo=$($C "$BASE/latency.txt" 2>/dev/null)
[ -n "$corpo" ] && ok "latency.txt responde" || erro "latency.txt sem resposta"

# 3) arquivos de download (tamanho conferido pelo cabeçalho)
for a in random350x350.jpg random1000x1000.jpg random4000x4000.jpg; do
  tam=$($C -I "$BASE/$a" 2>/dev/null | tr -d '\r' | awk 'tolower($1)=="content-length:"{print $2}')
  if [ -n "${tam:-}" ] && [ "$tam" -gt 100000 ]; then ok "$a ($tam bytes)"; else erro "$a ausente ou pequeno"; fi
done

# 4) upload.php aceita POST
head -c 200000 /dev/zero > "$TMP/up.bin"
cod=$($C -o /dev/null -w '%{http_code}' -X POST --data-binary @"$TMP/up.bin" -H 'Content-Type: application/octet-stream' "$BASE/upload.php" 2>/dev/null)
[ "$cod" = "200" ] && ok "upload.php aceita POST" || erro "upload.php devolveu HTTP ${cod:-?}"

# 5) taxa aproximada de download (arquivo de 2 MB; só uma ordem de grandeza)
vel=$($C -o /dev/null -w '%{speed_download}' "$BASE/random1000x1000.jpg" 2>/dev/null)
[ -n "${vel:-}" ] && awk -v v="$vel" 'BEGIN{printf "         download de 1 conexão: ~%.0f Mb/s\n", v*8/1000000}'

if [ "$falhas" -eq 0 ]; then
  echo "PRONTO: o teste de velocidade do app deve funcionar."
else
  echo "$falhas verificação(ões) falharam."
  exit 1
fi
