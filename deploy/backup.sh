#!/usr/bin/env bash
# IdeaScope daily backup (database + uploaded files).  Owner: Member 1 (deployment)
#
# Run on the server from the repository folder, by cron every night:
#   15 2 * * *  cd /home/ideascope/IDEASCOPE && ./deploy/backup.sh >> backups/backup.log 2>&1
#
# Makes in ./backups/:
#   db_<date>.dump        PostgreSQL custom-format dump (restore with pg_restore)
#   uploads_<date>.tar.gz Excel files, idea documents and generated proposals
# Keeps the last KEEP_DAYS days. Contabo makes no backups of its own, so also copy
# this folder off the server (see deploy/README_DEPLOY.md, "Backups").
set -euo pipefail
umask 077  # backups hold personal data: readable by the owner only

KEEP_DAYS="${KEEP_DAYS:-14}"
COMPOSE="docker compose -f docker-compose.prod.yml"
OUT="backups"
STAMP="$(date +%Y-%m-%d_%H%M)"

mkdir -p "$OUT"
chmod 700 "$OUT"

# read database name and user from .env (never print the password)
set -a
# shellcheck disable=SC1091
. ./.env
set +a

echo "[$(date -Is)] backup start"

# 1. database (inside the db container, streamed out; no password needed there)
$COMPOSE exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc > "$OUT/db_$STAMP.dump.part"
mv "$OUT/db_$STAMP.dump.part" "$OUT/db_$STAMP.dump"

# 2. uploaded and generated files (read from the api container's shared volume)
$COMPOSE exec -T api tar -C /data -czf - uploads > "$OUT/uploads_$STAMP.tar.gz.part"
mv "$OUT/uploads_$STAMP.tar.gz.part" "$OUT/uploads_$STAMP.tar.gz"

# a dump smaller than 1 KB means something went wrong
if [ "$(stat -c %s "$OUT/db_$STAMP.dump")" -lt 1024 ]; then
  echo "[$(date -Is)] ERROR: database dump is too small" >&2
  exit 1
fi

# 3. delete old backups
find "$OUT" -name 'db_*.dump' -mtime +"$KEEP_DAYS" -delete
find "$OUT" -name 'uploads_*.tar.gz' -mtime +"$KEEP_DAYS" -delete

echo "[$(date -Is)] backup done: db_$STAMP.dump ($(du -h "$OUT/db_$STAMP.dump" | cut -f1)),"\
     "uploads_$STAMP.tar.gz ($(du -h "$OUT/uploads_$STAMP.tar.gz" | cut -f1))"
