#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-${ROOT_DIR}/docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-${ROOT_DIR}/.env.production}"

[[ $# -eq 1 ]] || { echo "Usage: $0 /path/to/backup.dump" >&2; exit 1; }
BACKUP_PATH="$1"
CHECKSUM_PATH="${BACKUP_PATH}.sha256"

[[ -f "${ENV_FILE}" ]] || { echo "Missing production env file: ${ENV_FILE}" >&2; exit 1; }
[[ -s "${BACKUP_PATH}" ]] || { echo "Backup file is missing or empty: ${BACKUP_PATH}" >&2; exit 1; }

set -a
source "${ENV_FILE}"
set +a

if [[ -f "${CHECKSUM_PATH}" ]]; then
  (cd "$(dirname "${BACKUP_PATH}")" && sha256sum -c "$(basename "${CHECKSUM_PATH}")")
fi

docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" up -d database
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" exec -T database \
  pg_restore --list < "${BACKUP_PATH}" >/dev/null

docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" stop backend >/dev/null 2>&1 || true

restart_backend() {
  docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" up -d backend >/dev/null 2>&1 || true
}
trap restart_backend EXIT

docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" exec -T database \
  dropdb -U "${POSTGRES_USER}" --if-exists --force "${POSTGRES_DB}"
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" exec -T database \
  createdb -U "${POSTGRES_USER}" "${POSTGRES_DB}"
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" exec -T database \
  pg_restore -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --no-owner --no-acl < "${BACKUP_PATH}"

docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" up -d backend
trap - EXIT

echo "PostgreSQL restore completed from: ${BACKUP_PATH}"
