#!/bin/bash
# Tests der CP/A Workbench.  Einrichten: .venv/bin/pip install -r requirements-dev.txt
#
#   ./run_tests.sh              alles außer der vollständigen Installation (rund 1 Minute)
#   ./run_tests.sh schnell      ohne Bauen und Booten (Sekunden)
#   ./run_tests.sh boot         nur: bauen, im Emulator starten, Befehle eintippen
#   ./run_tests.sh installer    Paket bauen und wirklich installieren (lädt rund 200 MB)
#   ./run_tests.sh abdeckung    wie ohne Angabe, dazu die Zeilenabdeckung
#
# Weitere Angaben gehen an pytest, z. B.  ./run_tests.sh schnell -k handbuch
# Zahl der Prozesse: CPA_TEST_JOBS (Vorgabe 4)
set -e
cd "$(dirname "${BASH_SOURCE[0]}")"
PYTEST=(.venv/bin/python3 -B -m pytest -q -n "${CPA_TEST_JOBS:-4}" --dist loadgroup)
WAS="${1:-}"; [ $# -gt 0 ] && shift
case "$WAS" in
    "")         exec "${PYTEST[@]}" -m "not installer" "$@" ;;
    schnell)    exec "${PYTEST[@]}" -m "not bau and not boot and not installer" "$@" ;;
    boot)       exec "${PYTEST[@]}" -m boot "$@" ;;
    installer)  exec "${PYTEST[@]}" -m installer "$@" ;;
    abdeckung)  exec "${PYTEST[@]}" -m "not installer" --cov --cov-report=term-missing:skip-covered "$@" ;;
    *)          sed -n '2,12s/^# \{0,1\}//p' "$0"; exit 1 ;;
esac
