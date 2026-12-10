#!/usr/bin/env bash
# Installs LightFlow on Debian / Ubuntu / Linux Mint into /opt/lightflow (run as root).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PREFIX=/opt/lightflow

apt-get update
apt-get install -y python3 python3-venv libportaudio2 iputils-ping nodejs npm \
  alsa-utils pulseaudio-utils pipewire-alsa || true

python3 -m venv "$PREFIX/venv"
(cd "$ROOT/frontend" && npm ci && npm run build)
"$PREFIX/venv/bin/pip" install "$ROOT/backend"

id lightflow &>/dev/null || useradd --system --create-home --home-dir /var/lib/lightflow --groups audio lightflow
install -m 644 "$ROOT/deploy/lightflow.service" /etc/systemd/system/lightflow.service
systemctl daemon-reload
systemctl enable lightflow
systemctl restart lightflow
echo "LightFlow läuft auf http://<host>:8080"
