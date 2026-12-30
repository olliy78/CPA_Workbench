#!/bin/sh
# CP/A Workbench deinstallieren.  Eigene und geänderte Dateien bleiben liegen.
#   uninstall.sh [-y] [--purge]     --purge löscht auch sie
set -eu
WURZEL=$(CDPATH= cd -- "$(dirname -- "$(readlink -f -- "$0")")/.." && pwd)
BINDIR="$HOME/.local/bin"
APPDIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
FRAGEN=ja; PURGE=nein
for a in "$@"; do
    case "$a" in
        -y|--yes) FRAGEN=nein ;;
        --purge)  PURGE=ja ;;
        *) sed -n '2,3s/^# \{0,1\}//p' "$0"; exit 1 ;;
    esac
done
# Gelöscht wird nur, was sich als unsere Installation ausweist.
[ -f "$WURZEL/BESTAND.json" ] && [ -x "$WURZEL/python/bin/python3" ] \
    || { echo "Fehler: $WURZEL ist keine Installation der CP/A Workbench" >&2; exit 1; }

if [ "$FRAGEN" = ja ]; then
    if [ "$PURGE" = ja ]; then
        printf '%s samt ALLEN eigenen Änderungen löschen? [j/N] ' "$WURZEL"
    else
        printf 'CP/A Workbench in %s entfernen (eigene Dateien bleiben)? [j/N] ' "$WURZEL"
    fi
    IFS= read -r antwort || antwort=
    case "$antwort" in j|J|ja|Ja) ;; *) echo "Abgebrochen."; exit 1 ;; esac
fi

# Nur Verweise, die in DIESE Installation zeigen.
if [ "$(readlink "$BINDIR/cpa-workbench" 2>/dev/null)" = "$WURZEL/bin/cpa-workbench" ]; then
    rm -f "$BINDIR/cpa-workbench"
fi
if grep -qF "$WURZEL/bin/cpa-workbench" "$APPDIR/cpa-workbench.desktop" 2>/dev/null; then
    rm -f "$APPDIR/cpa-workbench.desktop"
fi
cd /
if [ "$PURGE" = ja ]; then
    rm -rf "${WURZEL:?}"
else
    PYTHONDONTWRITEBYTECODE=1 "$WURZEL/python/bin/python3" "$WURZEL/app/bestand.py" entfernen "$WURZEL"
    rm -rf "${WURZEL:?}/python" "${WURZEL:?}/bin"
    rmdir "$WURZEL" 2>/dev/null || true
fi
echo "Entfernt."
