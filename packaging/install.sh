#!/bin/sh
# CP/A Workbench - Installation unter Linux (x86_64), ohne Administratorrechte.
#
#   ./install.sh                  fragt nach dem Ordner
#   ./install.sh --prefix DIR     ohne Rückfrage dorthin
#   ./install.sh -y               ohne Rückfrage in den Vorschlag
#   ./install.sh --no-shortcut    kein Startmenü-Eintrag, kein Verweis in ~/.local/bin
#
# Alles liegt in EINEM Ordner: Programm, CP/A-Quellen und ein eigenes Python mit Qt und
# Greaseweazle.  Der Anwender arbeitet darin; deshalb schlägt das Skript einen sichtbaren
# Ordner im Heimatverzeichnis vor und lässt bei einem Update eigene Änderungen stehen
# (app/bestand.py).  Geht etwas schief, kommt die alte Fassung zurück.
#
# Gelöscht wird nur mit ${VAR:?}: ist die Variable leer, bricht die Shell ab.
set -eu

HIER=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
BINDIR="$HOME/.local/bin"
APPDIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
PREFIX=
FRAGEN=ja
VERKNUEPFEN=ja

die()  { printf 'Fehler: %s\n' "$*" >&2; exit 1; }
info() { printf '==> %s\n' "$*"; }

while [ $# -gt 0 ]; do
    case "$1" in
        --prefix)      [ $# -ge 2 ] || die "--prefix braucht einen Ordner"; PREFIX=$2; shift 2 ;;
        --prefix=*)    PREFIX=${1#*=}; shift ;;
        -y|--yes)      FRAGEN=nein; shift ;;
        --no-shortcut) VERKNUEPFEN=nein; shift ;;
        -h|--help)     sed -n '2,7s/^# \{0,1\}//p' "$0"; exit 0 ;;
        *) die "unbekannte Option: $1 (--help zeigt die Liste)" ;;
    esac
done

[ "$(uname -s)-$(uname -m)" = Linux-x86_64 ] || die "das Paket ist für Linux auf x86_64"
[ -f "$HIER/payload/BESTAND.json" ] || die "payload/ fehlt neben $0 - Paket vollständig entpackt?"
. "$HIER/python.pin"

if [ -z "$PREFIX" ]; then
    PREFIX="$HOME/CPA_Workbench"
    # Eine vorhandene Installation wird aktualisiert, auch wenn sie woanders liegt.
    alt=$(readlink -f "$BINDIR/cpa-workbench" 2>/dev/null || true)
    case "$alt" in */bin/cpa-workbench)
        if [ -f "${alt%/bin/cpa-workbench}/BESTAND.json" ]; then PREFIX=${alt%/bin/cpa-workbench}; fi ;;
    esac
    if [ "$FRAGEN" = ja ] && [ -t 0 ]; then
        printf 'Ordner der CP/A Workbench [%s]: ' "$PREFIX"
        IFS= read -r antwort || antwort=
        if [ -n "$antwort" ]; then PREFIX=$antwort; fi
    fi
fi
case "$PREFIX" in
    "~")   PREFIX=$HOME ;;
    "~/"*) PREFIX="$HOME/${PREFIX#"~/"}" ;;
esac
case "$PREFIX" in /*) ;; *) PREFIX="$(pwd)/$PREFIX" ;; esac
PREFIX=${PREFIX%/}

# Nur ein leerer Ordner oder eine Installation von uns darf Ziel sein: Update und
# Deinstallation löschen dort Dateien.
if [ -z "$PREFIX" ] || [ "$PREFIX" = "${HOME%/}" ]; then die "bitte einen eigenen Ordner angeben"; fi
if [ -e "$PREFIX" ] && [ ! -f "$PREFIX/BESTAND.json" ] && [ -n "$(ls -A "$PREFIX" 2>/dev/null)" ]; then
    die "$PREFIX ist nicht leer und keine Installation der CP/A Workbench"
fi
NEU=nein; [ -f "$PREFIX/BESTAND.json" ] || NEU=ja
mkdir -p "$PREFIX" 2>/dev/null || die "Ordner nicht anlegbar: $PREFIX"
[ -w "$PREFIX" ] || die "Ordner nicht beschreibbar: $PREFIX"
frei=$(df -Pk "$PREFIX" | awk 'NR==2 {print int($4/1024)}')
if [ "$frei" -lt 700 ]; then die "nur $frei MB frei, gebraucht werden 700 MB"; fi

info "CP/A Workbench $(cat "$HIER/payload/VERSION") nach $PREFIX"
ARBEIT=$(mktemp -d)
FERTIG=nein
BEGONNEN=nein
PY="$PREFIX/python/bin/python3"

ende() {
    status=$?
    trap - EXIT
    rm -rf "${ARBEIT:?}"
    if [ "$FERTIG" = nein ] && [ "$BEGONNEN" = ja ]; then
        if [ "$NEU" = ja ]; then
            info "Nicht abgeschlossen - das Angelegte wird entfernt"
            rm -rf "${PREFIX:?}"            # war vor dem Lauf leer oder nicht vorhanden
        else
            info "Nicht abgeschlossen - die vorherige Fassung kommt zurück"
            if [ -d "$PREFIX/.update-alt" ]; then
                "$PY" "$HIER/payload/app/bestand.py" zurueck "$PREFIX" || true
            fi
            if [ -d "$PREFIX/python.alt" ]; then
                rm -rf "${PREFIX:?}/python"; mv "$PREFIX/python.alt" "$PREFIX/python"
            fi
        fi
    fi
    exit "$status"
}
trap ende EXIT
trap 'exit 130' INT TERM HUP

# Erst laden und prüfen, dann die alte Fassung anfassen.
if [ -n "${CPA_PYTHON_ARCHIV:-}" ]; then
    cp "$CPA_PYTHON_ARCHIV" "$ARBEIT/python.tar.gz"     # schon geladen (auch für die Tests)
else
    info "Python laden (35 MB)"
    if command -v curl >/dev/null 2>&1; then
        curl -fSL --retry 3 --connect-timeout 20 --progress-bar -o "$ARBEIT/python.tar.gz" "$PY_URL" \
            || die "Download fehlgeschlagen (kein Netz?): $PY_URL"
    elif command -v wget >/dev/null 2>&1; then
        wget -q --tries=3 --timeout=20 -O "$ARBEIT/python.tar.gz" "$PY_URL" \
            || die "Download fehlgeschlagen (kein Netz?): $PY_URL"
    else
        die "weder curl noch wget gefunden"
    fi
fi
[ "$(sha256sum "$ARBEIT/python.tar.gz" | cut -d' ' -f1)" = "$PY_SHA256" ] \
    || die "Prüfsumme des Python-Archivs stimmt nicht - es wird nicht verwendet"

BEGONNEN=ja
# Ein python.alt stammt aus einem abgebrochenen Lauf und ist dann die gültige Fassung.
if [ -d "$PREFIX/python.alt" ]; then
    rm -rf "${PREFIX:?}/python"
elif [ -d "$PREFIX/python" ]; then
    mv "$PREFIX/python" "$PREFIX/python.alt"
fi
tar -xzf "$ARBEIT/python.tar.gz" -C "$PREFIX"

info "Qt und Greaseweazle laden (rund 150 MB)"
# Fremde Python-Einstellungen des Anwenders dürfen nicht hineinspielen.
unset PYTHONHOME PYTHONPATH PYTHONUSERBASE PIP_REQUIRE_VIRTUALENV PIP_TARGET PIP_USER || true
PYTHONNOUSERSITE=1; export PYTHONNOUSERSITE
"$PY" -m pip install -q --disable-pip-version-check --no-input --no-cache-dir --root-user-action=ignore \
    --only-binary :all: --require-hashes -r "$HIER/requirements.lock" \
    || die "Qt ließ sich nicht laden (kein Netz? Proxy?)"
"$PY" -m pip install -q --disable-pip-version-check --no-input --root-user-action=ignore \
    --no-deps --no-index "$HIER"/wheels/*.whl || die "Greaseweazle ließ sich nicht einrichten"

info "Programm und Quellen kopieren"
if [ "$NEU" = nein ]; then "$PY" "$HIER/payload/app/bestand.py" sichern "$PREFIX"; fi
"$PY" "$HIER/payload/app/bestand.py" kopieren "$HIER/payload" "$PREFIX"
mkdir -p "$PREFIX/bin"
cat > "$PREFIX/bin/cpa-workbench" <<'STARTER'
#!/bin/sh
# Starter der CP/A Workbench.  Findet die Installation über den eigenen Ort.
WURZEL=$(CDPATH= cd -- "$(dirname -- "$(readlink -f -- "$0")")/.." && pwd)
unset PYTHONHOME PYTHONPATH
PYTHONNOUSERSITE=1; export PYTHONNOUSERSITE
exec "$WURZEL/python/bin/python3" "$WURZEL/cpa_workbench.py" "$@"
STARTER
cp "$HIER/uninstall.sh" "$PREFIX/bin/uninstall.sh"
chmod +x "$PREFIX/bin/cpa-workbench" "$PREFIX/bin/uninstall.sh"

info "Prüfen (Testbau und Fenster)"
"$PY" "$PREFIX/app/rauchtest.py" || die "die Workbench läuft hier nicht (Meldung oben)"
# Der Rauchtest läuft ohne Bildschirm; die Bibliotheken für X11 prüft er nicht.
fehlend=$(ldd "$PREFIX"/python/lib/python3*/site-packages/PySide6/Qt/plugins/platforms/libqxcb.so \
          2>/dev/null | awk '/not found/ {print $1}' | sort -u | tr '\n' ' ')
if [ -n "$fehlend" ]; then
    printf 'Hinweis: für X11 fehlen Systembibliotheken: %s\n' "$fehlend"
    printf '         Debian/Ubuntu: sudo apt install libxcb-cursor0 libxkbcommon-x11-0 libegl1\n'
fi

"$PY" "$PREFIX/app/bestand.py" zusammenfuehren "$PREFIX"
FERTIG=ja
rm -rf "${PREFIX:?}/python.alt"

if [ "$VERKNUEPFEN" = ja ]; then
    mkdir -p "$BINDIR" "$APPDIR"
    ln -sfn "$PREFIX/bin/cpa-workbench" "$BINDIR/cpa-workbench"
    # Ersetzt wird ohne sed: im Pfad darf jedes Zeichen vorkommen.
    while IFS= read -r zeile; do
        case "$zeile" in
            *@WURZEL@*) printf '%s%s%s\n' "${zeile%%@WURZEL@*}" "$PREFIX" "${zeile#*@WURZEL@}" ;;
            *) printf '%s\n' "$zeile" ;;
        esac
    done < "$HIER/cpa-workbench.desktop.in" > "$APPDIR/cpa-workbench.desktop"
    if command -v update-desktop-database >/dev/null 2>&1; then
        update-desktop-database "$APPDIR" >/dev/null 2>&1 || true
    fi
fi

info "Fertig ($(du -sh "$PREFIX" | cut -f1))"
printf '    Starten:         Startmenü "CP/A Workbench" oder %s\n' "$PREFIX/bin/cpa-workbench"
printf '    Deinstallieren:  %s\n' "$PREFIX/bin/uninstall.sh"
