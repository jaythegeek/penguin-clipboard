#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVICE_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
SERVICE_FILE="$SERVICE_DIR/penguin-clipboard.service"

mkdir -p "$SERVICE_DIR"
cd "$ROOT_DIR"
uv sync

cat > "$SERVICE_FILE" <<SERVICE
[Unit]
Description=Penguin Clipboard iOS to Linux bridge
After=network-online.target graphical-session.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$ROOT_DIR
ExecStart=$ROOT_DIR/.venv/bin/penguin-clipboard serve
Restart=on-failure
RestartSec=2

[Install]
WantedBy=default.target
SERVICE

systemctl --user daemon-reload
systemctl --user enable --now penguin-clipboard.service

echo "Installed and started penguin-clipboard.service"
echo "Run: systemctl --user status penguin-clipboard.service"
echo "Pair: $ROOT_DIR/.venv/bin/penguin-clipboard pair"
