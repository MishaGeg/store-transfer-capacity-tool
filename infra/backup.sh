#!/bin/bash
set -euo pipefail
umask 077

BUCKET="${BACKUP_BUCKET:?Set BACKUP_BUCKET}"
PING_URL="${PING_URL:?Set PING_URL}"
FOLDER=/home/ssm-user/backups
FILE="$FOLDER/store_transfer-$(date -u +%Y%m%dT%H%M%SZ).dump"

cd /home/ssm-user/store-transfer-capacity-tool

timeout 300 docker compose exec -T db pg_dump -U store_app -d store_transfer -Fc < /dev/null > "$FILE"
timeout 300 docker compose exec -T db pg_restore -f - < "$FILE" > /dev/null
timeout 300 /snap/bin/aws s3 cp --no-progress "$FILE" "s3://$BUCKET/daily/"

find "$FOLDER" -name 'store_transfer-*.dump' -mtime +14 -delete
echo "Backup finished: $FILE"
curl -fsS -m 10 --retry 5 -o /dev/null "$PING_URL" || echo "Backup succeeded, but the ping failed"
