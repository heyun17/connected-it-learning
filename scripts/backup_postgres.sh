#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-${ROOT_DIR}/docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-${ROOT_DIR}/.env.production}"

[[ -f "${ENV_FILE}" ]] || { echo "Missing production env file: ${ENV_FILE}" >&2; exit 1; }

set -a
source "${ENV_FILE}"
set +a

BACKUP_DIR="${POSTGRES_BACKUP_DIR:-/srv/connected-it-learning/backups}"
RETENTION_DAYS="${POSTGRES_BACKUP_RETENTION_DAYS:-14}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_NAME="connected_it_learning_${TIMESTAMP}.dump"
BACKUP_PATH="${BACKUP_DIR}/${BACKUP_NAME}"
TMP_PATH="${BACKUP_PATH}.tmp"
CHECKSUM_PATH="${BACKUP_PATH}.sha256"

umask 077
mkdir -p "${BACKUP_DIR}"
trap 'rm -f "${TMP_PATH}"' EXIT

docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" exec -T database \
  pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" \
  --format=custom --no-owner --no-acl > "${TMP_PATH}"

[[ -s "${TMP_PATH}" ]] || { echo "Backup is empty." >&2; exit 1; }
mv "${TMP_PATH}" "${BACKUP_PATH}"

(
  cd "${BACKUP_DIR}"
  sha256sum "${BACKUP_NAME}" > "$(basename "${CHECKSUM_PATH}")"
)

if [[ -n "${OCI_BACKUP_BUCKET:-}" ]]; then
  command -v oci >/dev/null 2>&1 || {
    echo "OCI_BACKUP_BUCKET is set but OCI CLI is not installed." >&2
    exit 1
  }
  oci os object put --bucket-name "${OCI_BACKUP_BUCKET}" --file "${BACKUP_PATH}" \
    --name "postgres/${BACKUP_NAME}" --force >/dev/null
  oci os object put --bucket-name "${OCI_BACKUP_BUCKET}" --file "${CHECKSUM_PATH}" \
    --name "postgres/$(basename "${CHECKSUM_PATH}")" --force >/dev/null
fi

find "${BACKUP_DIR}" -type f -name 'connected_it_learning_*.dump' -mtime "+${RETENTION_DAYS}" -delete
find "${BACKUP_DIR}" -type f -name 'connected_it_learning_*.dump.sha256' -mtime "+${RETENTION_DAYS}" -delete

echo "PostgreSQL backup completed: ${BACKUP_PATH}"
