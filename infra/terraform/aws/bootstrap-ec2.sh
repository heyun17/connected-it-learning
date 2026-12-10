#!/usr/bin/env bash

set -Eeuo pipefail

export DEBIAN_FRONTEND=noninteractive

trap 'echo "[ERROR] Bootstrap failed at line ${LINENO}" >&2' ERR

if [[ "${EUID}" -ne 0 ]]; then
    echo "Run this script with sudo."
    exit 1
fi

source /etc/os-release

if [[ "${ID}" != "ubuntu" || "${VERSION_ID}" != "24.04" ]]; then
    echo "This script requires Ubuntu 24.04 LTS."
    exit 1
fi

if [[ "$(dpkg --print-architecture)" != "amd64" ]]; then
    echo "This script requires x86_64 architecture."
    exit 1
fi

echo "[0/6] Waiting for internet connectivity"

NETWORK_READY=false

for ((attempt=1; attempt<=60; attempt++)); do
    if curl -fsS --connect-timeout 5 --max-time 10 \
        https://download.docker.com/linux/ubuntu/gpg \
        -o /dev/null; then
        NETWORK_READY=true
        break
    fi

    echo "Waiting for network... (${attempt}/60)"
    sleep 5
done

if [[ "${NETWORK_READY}" != "true" ]]; then
    echo "[ERROR] Internet connectivity unavailable."
    exit 1
fi

echo "Internet connectivity confirmed."

echo "[1/6] Installing base packages"

apt-get update
apt-get install -y \
    ca-certificates \
    curl \
    unzip \
    jq \
    git \
    postgresql-client-16

echo "[2/6] Configuring Docker repository"

install -m 0755 -d /etc/apt/keyrings

curl -fsSL --retry 3 \
    https://download.docker.com/linux/ubuntu/gpg \
    -o /etc/apt/keyrings/docker.asc

chmod a+r /etc/apt/keyrings/docker.asc

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list

echo "[3/6] Installing Docker Engine and Compose"

apt-get update
apt-get install -y \
    docker-ce \
    docker-ce-cli \
    containerd.io \
    docker-buildx-plugin \
    docker-compose-plugin

echo "[4/6] Enabling Docker service"

systemctl enable --now docker

echo "[5/6] Installing AWS CLI v2"

if ! command -v aws >/dev/null 2>&1; then
    TMP_DIR="$(mktemp -d)"
    trap 'rm -rf "${TMP_DIR}"' EXIT

    curl -fsSL --retry 3 \
        https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip \
        -o "${TMP_DIR}/awscliv2.zip"

    unzip -q "${TMP_DIR}/awscliv2.zip" -d "${TMP_DIR}"

    "${TMP_DIR}/aws/install"
else
    echo "AWS CLI is already installed."
fi

echo "[6/6] Verifying installed software"

git --version
docker --version
docker compose version
aws --version
psql --version
systemctl is-active docker
systemctl is-enabled docker

echo "EC2 bootstrap completed successfully."
