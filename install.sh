#!/usr/bin/env bash
# Install fetch script + systemd timer + StreamController plugin.
# Linux-only. Requires: Firefox (logged into claude.ai), Python 3.10+, StreamController as Flatpak.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
BIN_DIR="$HOME/.local/bin"
SYSTEMD_USER_DIR="$HOME/.config/systemd/user"
PLUGIN_PARENT="$HOME/.var/app/com.core447.StreamController/data/plugins"
PLUGIN_DIR="$PLUGIN_PARENT/com_sauay_ClaudeUsage"

echo "==> Installing fetch script"
mkdir -p "$BIN_DIR"
install -m 0755 "$REPO_DIR/fetch_usage.py" "$BIN_DIR/claude-usage-fetch"

echo "==> Installing curl_cffi (host Python)"
python3 -m pip install --user --upgrade curl_cffi loguru

echo "==> Installing systemd user units"
mkdir -p "$SYSTEMD_USER_DIR"
install -m 0644 "$REPO_DIR/systemd/claude-usage.service" "$SYSTEMD_USER_DIR/"
install -m 0644 "$REPO_DIR/systemd/claude-usage.timer"   "$SYSTEMD_USER_DIR/"
systemctl --user daemon-reload
systemctl --user enable --now claude-usage.timer

echo "==> Installing StreamController plugin"
if [ ! -d "$PLUGIN_PARENT" ]; then
    echo "  StreamController plugin dir not found at $PLUGIN_PARENT"
    echo "  Install StreamController as Flatpak first:"
    echo "    flatpak install flathub com.core447.StreamController"
    exit 1
fi
rm -rf "$PLUGIN_DIR"
cp -r "$REPO_DIR/plugin/com_sauay_ClaudeUsage" "$PLUGIN_DIR"

echo
echo "==> Done."
echo "   - Run a one-shot fetch:           claude-usage-fetch --debug"
echo "   - Restart StreamController:       flatpak kill com.core447.StreamController"
echo "   - Then add the actions Claude Session Usage / Claude Weekly Usage to two keys."
