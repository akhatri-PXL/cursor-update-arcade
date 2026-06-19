#!/usr/bin/env bash
set -euo pipefail

APP_ID="com.github.aakash.cursor_update_arcade"
PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALL_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/cursor-update-arcade"
BIN_DIR="$HOME/.local/bin"
APPLICATIONS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"

command -v python3 >/dev/null || {
  echo "python3 is required."
  exit 1
}

python3 - <<'PY' >/dev/null || {
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
PY
  echo "Python GTK bindings are required."
  echo "On Ubuntu, install them with:"
  echo "  sudo apt install python3-gi gir1.2-gtk-3.0 policykit-1"
  exit 1
}

command -v pkexec >/dev/null || {
  echo "pkexec is required for graphical authentication."
  echo "On Ubuntu, install it with:"
  echo "  sudo apt install policykit-1"
  exit 1
}

mkdir -p "$INSTALL_DIR/src" "$BIN_DIR" "$APPLICATIONS_DIR" "$ICON_DIR"
rm -rf "$INSTALL_DIR/src/cursor_update_arcade"
cp -R "$PROJECT_DIR/src/cursor_update_arcade" "$INSTALL_DIR/src/"
cp "$PROJECT_DIR/assets/icons/cursor-update-arcade.svg" "$ICON_DIR/$APP_ID.svg"

cat > "$BIN_DIR/cursor-update-arcade" <<EOF
#!/usr/bin/env bash
export PYTHONPATH="$INSTALL_DIR/src:\${PYTHONPATH:-}"
exec python3 -m cursor_update_arcade "\$@"
EOF
chmod 0755 "$BIN_DIR/cursor-update-arcade"

sed "s|@EXEC@|$BIN_DIR/cursor-update-arcade|g" \
  "$PROJECT_DIR/packaging/$APP_ID.desktop.in" \
  > "$APPLICATIONS_DIR/$APP_ID.desktop"

chmod 0644 "$APPLICATIONS_DIR/$APP_ID.desktop"

if command -v update-desktop-database >/dev/null; then
  update-desktop-database "$APPLICATIONS_DIR" >/dev/null 2>&1 || true
fi

if command -v gtk-update-icon-cache >/dev/null; then
  gtk-update-icon-cache -f -t "${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor" >/dev/null 2>&1 || true
fi

echo "Installed Cursor Update Arcade."
echo "Launch it from your app menu, or run:"
echo "  cursor-update-arcade"
