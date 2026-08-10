#!/usr/bin/env bash
# Daily PostgreSQL backup (TZ §59-61: backups are a day-one requirement, not a nice-to-have).
#
# Usage:
#   ./scripts/backup_db.sh                 # backs up using DATABASE_URL_SYNC from .env
#
# Cron example (2:30 AM server time, keep going even if one run fails):
#   30 2 * * * cd /path/to/digital-hub && ./scripts/backup_db.sh >> /var/log/digitalhub-backup.log 2>&1
#
# Restore:
#   gunzip -c backups/digitalhub_2026-08-10_0230.sql.gz | psql "$DATABASE_URL_SYNC"

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$SCRIPT_DIR"

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

: "${DATABASE_URL_SYNC:?DATABASE_URL_SYNC must be set (see .env.example)}"

BACKUP_DIR="${BACKUP_DIR:-$SCRIPT_DIR/backups}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
TIMESTAMP="$(date +%Y-%m-%d_%H%M)"
OUT_FILE="$BACKUP_DIR/digitalhub_${TIMESTAMP}.sql.gz"

mkdir -p "$BACKUP_DIR"

pg_dump --no-owner --no-privileges "$DATABASE_URL_SYNC" | gzip > "$OUT_FILE"

echo "Backup written to $OUT_FILE ($(du -h "$OUT_FILE" | cut -f1))"

find "$BACKUP_DIR" -name 'digitalhub_*.sql.gz' -mtime "+${RETENTION_DAYS}" -delete
