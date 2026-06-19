#!/usr/bin/env bash
set -euo pipefail

APP_ID="com.github.aakash.cursor_update_arcade"
INSTALL_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/cursor-update-arcade"
BIN_PATH="$HOME/.local/bin/cursor-update-arcade"
APPLICATIONS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"

rm -rf "$INSTALL_DIR"
rm -f "$BIN_PATH"
rm -f "$APPLICATIONS_DIR/$APP_ID.desktop"
rm -f "$ICON_DIR/$APP_ID.svg"

if command -v update-desktop-database >/dev/null; then
  update-desktop-database "$APPLICATIONS_DIR" >/dev/null 2>&1 || true
fi

if command -v gtk-update-icon-cache >/dev/null; then
  gtk-update-icon-cache -f -t "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" >/dev/null 2>&1 || true
fi

echo "Uninstalled Cursor Update Arcade."
