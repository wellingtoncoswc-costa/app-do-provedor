#!/usr/bin/env bash
# Backup do Redis do app do assinante: snapshot RDB consistente, com retenção.
# O Redis guarda sessões e a lista de aparelhos (as chaves contêm CPF/CNPJ): trate o backup como dado pessoal
# (diretório 0700, retenção curta). Perdê-lo só desloga os assinantes; não há dado de pagamento.
# Agendar (usuário do deploy, no grupo docker):  17 3 * * *  /caminho/infra/backup-redis.sh
set -euo pipefail

DEST="${DEST:-$HOME/backups/abby-assinante}"
MANTER_DIAS="${MANTER_DIAS:-7}"
CONTEINER="${CONTEINER:-abby-assinante-prod-redis-1}"

umask 077
mkdir -p "$DEST"
chmod 700 "$DEST"

docker exec "$CONTEINER" redis-cli --rdb /tmp/backup.rdb >/dev/null 2>&1 || { echo "falha ao gerar o snapshot do Redis" >&2; exit 1; }
arquivo="$DEST/redis-$(date +%Y-%m-%d_%H%M).rdb"
docker cp "$CONTEINER:/tmp/backup.rdb" "$arquivo"
chmod 600 "$arquivo"   # o docker cp ignora o umask
docker exec "$CONTEINER" rm -f /tmp/backup.rdb

[ -s "$arquivo" ] || { echo "backup vazio: $arquivo" >&2; rm -f "$arquivo"; exit 1; }
find "$DEST" -name 'redis-*.rdb' -mtime +"$MANTER_DIAS" -delete
echo "backup ok: $arquivo ($(du -h "$arquivo" | cut -f1))"
