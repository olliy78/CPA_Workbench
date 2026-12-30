#!/bin/bash
# CP/A Workbench - Starter für eine Git-Arbeitskopie (Gegenstück zu run_a5120emu.sh).
# Eine Installation hat ihren eigenen Starter (bin/cpa-workbench, Startmenü).
set -e

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$PROJECT_DIR/.venv/bin/python3"

if [ ! -x "$PYTHON" ]; then
    echo "FEHLER: keine Python-Umgebung unter $PROJECT_DIR/.venv"
    echo ""
    echo "Anlegen mit:"
    echo "  python3 -m venv .venv"
    echo "  .venv/bin/pip install -r requirements.txt"
    exit 1
fi

# Den Interpreter direkt aufrufen statt `source activate`: activate trägt den Pfad des
# .venv absolut ein und zeigt in einer kopierten Arbeitskopie auf das falsche.
exec "$PYTHON" "$PROJECT_DIR/cpa_workbench.py" "$@"
