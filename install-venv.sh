#!/bin/bash
# Kijelzo (monitor-config) — csak a Python venv + PySide6 rész.
#
# .desktop fájlból is indítható (dupla kattintás).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "== Python venv + PySide6 =="
if [ ! -d .venv ]; then
    python3 -m venv .venv
fi
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install PySide6 -q

echo
echo "Kész."
read -n 1 -s -r -p "Nyomj meg egy billentyűt a bezáráshoz..."
echo
