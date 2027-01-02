#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_DIR="$(cd "$SCRIPT_DIR/../src/sunlit_bitmap" && pwd)"
WEB_DIR="$(cd "$SCRIPT_DIR/../web" && pwd)"
INSTALL_DIR="${HOME}/.local/bin"
LIB_DIR="${HOME}/.local/lib/sunlit-bitmap"

echo "===================================================="
echo "           SBM INSTALLER (macOS/Linux)"
echo "===================================================="
echo

if [ ! -f "$SRC_DIR/sbm.py" ]; then
  echo "[ERROR] Could not find sbm.py at $SRC_DIR/sbm.py"
  exit 1
fi

mkdir -p "$INSTALL_DIR" "$LIB_DIR"

echo "[+] Installing scripts to $LIB_DIR..."
cp "$SRC_DIR/sbm.py" "$LIB_DIR/sbm.py"
cp "$SRC_DIR/sbm2png.py" "$LIB_DIR/sbm2png.py"
if [ -f "$SRC_DIR/__init__.py" ]; then
  cp "$SRC_DIR/__init__.py" "$LIB_DIR/__init__.py"
fi
if [ -f "$WEB_DIR/sbm.js" ]; then
  cp "$WEB_DIR/sbm.js" "$LIB_DIR/sbm.js"
fi

echo "[+] Creating command wrappers in $INSTALL_DIR..."
cat > "$INSTALL_DIR/sbm" <<'WRAP'
#!/usr/bin/env bash
exec python3 "$HOME/.local/lib/sunlit-bitmap/sbm.py" "$@"
WRAP

cat > "$INSTALL_DIR/sbm2png" <<'WRAP'
#!/usr/bin/env bash
exec python3 "$HOME/.local/lib/sunlit-bitmap/sbm2png.py" "$@"
WRAP

chmod +x "$INSTALL_DIR/sbm" "$INSTALL_DIR/sbm2png" "$LIB_DIR/sbm.py" "$LIB_DIR/sbm2png.py"

case ":$PATH:" in
  *":$INSTALL_DIR:"*) echo "[*] $INSTALL_DIR is already in PATH." ;;
  *)
    echo "[!] $INSTALL_DIR is not in your PATH."
    echo "    Add this to your shell profile:"
    echo "      export PATH=\"\$HOME/.local/bin:\$PATH\""
    ;;
esac

echo
echo "===================================================="
echo "SBM installation complete!"
echo "Commands installed: sbm, sbm2png"
echo "===================================================="
