#!/usr/bin/env bash
set -euo pipefail

SERVICE_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
SERVICE_FILE="$SERVICE_DIR/penguin-clipboard.service"

systemctl --user disable --now penguin-clipboard.service 2>/dev/null || true
rm -f "$SERVICE_FILE"
systemctl --user daemon-reload

echo "Removed penguin-clipboard.service"
echo "Config remains at ~/.config/penguin-clipboard/config.json"
