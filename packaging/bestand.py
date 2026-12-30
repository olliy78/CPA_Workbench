# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Bestand einer Installation: Update und Deinstallation ohne Verlust eigener Arbeit.

Anders als bei den meisten Programmen ARBEITET der Anwender in der Installation: die
Workbench schreibt die Konfiguration in src/, und er ändert dort selbst Quellen.  Das Paket
bringt deshalb BESTAND.json mit (Datei -> SHA256 im Auslieferungszustand).  Was davon
abweicht oder nicht darin steht, gehört dem Anwender.

Nur Standardbibliothek; läuft mit dem Python der Installation, unter Linux aus install.sh,
unter Windows aus dem Installationsassistenten:

    bestand.py sichern   <wurzel>      vor dem Kopieren: den alten Stand beiseitelegen
    bestand.py kopieren  <paket> <wurzel>              (nur Linux; Windows kopiert Inno)
    bestand.py zusammenfuehren <wurzel>                nach dem Kopieren
    bestand.py zurueck   <wurzel>      nach einem Fehlschlag: Stand vor `sichern`
    bestand.py entfernen <wurzel>      alles Ausgelieferte löschen, Eigenes stehen lassen
    bestand.py retten    <wurzel>      Geändertes nach "Eigene Fassungen" kopieren
"""

import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

BESTAND = 'BESTAND.json'
ABLAGE = '.update-alt'                  # die alte Fassung während eines Updates
EIGENES = 'Eigene Fassungen'            # hierhin kommt, was sich nicht zusammenführen ließ
#: Gehört nicht zum Bestand und wird von keinem Schritt als "eigene Datei" angesehen.
UEBERGEHEN = {'python', 'python.alt', '.venv', 'build', 'bin', '__pycache__', EIGENES,
              ABLAGE, ABLAGE + '.unfertig',
              'unins000.exe', 'unins000.dat', 'unins000.msg', 'installation.log'}


def summe(pfad):
    return hashlib.sha256(pfad.read_bytes()).hexdigest()


def lies_bestand(wurzel):
    try:
        return json.loads((wurzel / BESTAND).read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {}                       # Installation der Version 0.3 oder älter


def dateien(wurzel):
    """Alle Dateien der Installation als relative Namen mit '/'."""
    for eintrag in sorted(wurzel.iterdir()):
        if eintrag.name in UEBERGEHEN:
            continue
        for p in ([eintrag] if not eintrag.is_dir() else sorted(eintrag.rglob('*'))):
            if p.is_file() and '__pycache__' not in p.parts:
                yield p.relative_to(wurzel).as_posix()


def kopiere(von, nach):
    nach.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(von, nach)


def leere_ordner_weg(wurzel, namen):
    ordner = {o for n in namen for o in (wurzel / n).parents if wurzel in o.parents}
    for o in sorted(ordner, key=lambda o: -len(o.parts)):
        shutil.rmtree(o / '__pycache__', ignore_errors=True)
        try:
            o.rmdir()
        except OSError:
            pass                        # nicht leer oder schon weg


def sichern(wurzel):
    ablage = wurzel / ABLAGE
    if ablage.exists():
        zurueck(wurzel)                 # Rest eines abgebrochenen Updates IST der alte Stand
    if not wurzel.is_dir():
        return
    neu = wurzel / (ABLAGE + '.unfertig')
    shutil.rmtree(neu, ignore_errors=True)
    neu.mkdir()
    for name in dateien(wurzel):
        kopiere(wurzel / name, neu / name)
    neu.rename(ablage)                  # erst vollständig, dann gültig


def zurueck(wurzel):
    ablage = wurzel / ABLAGE
    if not ablage.is_dir():
        return
    alt = {p.relative_to(ablage).as_posix() for p in ablage.rglob('*') if p.is_file()}
    neu = [n for n in dateien(wurzel) if n not in alt]
    for name in neu:
        (wurzel / name).unlink()
    leere_ordner_weg(wurzel, neu)
    for name in alt:
        kopiere(ablage / name, wurzel / name)
    shutil.rmtree(ablage)


def kopieren(paket, wurzel):
    for name in [*lies_bestand(paket), BESTAND]:
        ziel = wurzel / name
        ziel.unlink(missing_ok=True)    # sonst "text file busy" bei laufendem Programm
        kopiere(paket / name, ziel)


def zusammenfuehren(wurzel):
    """Eigene Änderungen in die neue Fassung übernehmen.  Gibt die Konflikte zurück."""
    ablage = wurzel / ABLAGE
    if not ablage.is_dir():
        return []
    alt, neu = lies_bestand(ablage), lies_bestand(wurzel)
    konflikte, veraltet = [], []
    for name in sorted(p.relative_to(ablage).as_posix() for p in ablage.rglob('*') if p.is_file()):
        if name == BESTAND:
            continue
        inhalt = summe(ablage / name)
        geaendert = alt.get(name) != inhalt
        if name not in neu:
            if not geaendert:
                veraltet.append(name)   # früher ausgeliefert, jetzt nicht mehr
            # sonst: eigene Datei, sie liegt unberührt an ihrem Platz
        elif not alt and not name.startswith(('src/', 'additions/', 'config/')):
            pass                        # Version bis 0.3 ohne Bestand: Programm, nichts Eigenes
        elif geaendert and inhalt != neu[name]:
            if alt.get(name) == neu[name]:
                kopiere(ablage / name, wurzel / name)       # nur der Anwender hat geändert
            else:
                konflikte.append(name)                      # beide: die neue Fassung gilt
    for name in veraltet:
        (wurzel / name).unlink(missing_ok=True)
    leere_ordner_weg(wurzel, veraltet)
    if konflikte:
        ordner = wurzel / EIGENES / time.strftime('Update %Y-%m-%d %H%M%S')
        for name in konflikte:
            kopiere(ablage / name, ordner / name)
        print('Diese Dateien haben Sie UND die neue Version geändert. Installiert ist die neue,')
        print(f'Ihre liegt in "{ordner}":')
        for name in konflikte:
            print('  ' + name)
    shutil.rmtree(ablage)
    return konflikte


def geaenderte(wurzel):
    bestand = lies_bestand(wurzel)
    return [n for n in dateien(wurzel)
            if n not in (BESTAND, '.config') and bestand.get(n) != summe(wurzel / n)]


def retten(wurzel):
    namen = geaenderte(wurzel)
    if namen:
        ordner = wurzel / EIGENES / time.strftime('Deinstallation %Y-%m-%d %H%M%S')
        for name in namen:
            kopiere(wurzel / name, ordner / name)
        print(f'{len(namen)} eigene oder geänderte Dateien liegen in "{ordner}"')


def entfernen(wurzel):
    bestand = lies_bestand(wurzel)
    if not bestand:
        sys.exit(f'{wurzel}: {BESTAND} fehlt, das ist keine Installation der CP/A Workbench')
    bleibt = set(geaenderte(wurzel))
    # Ein Name mit ".." zeigte aus der Installation heraus.
    weg = [n for n in [*bestand, BESTAND, '.config']
           if n not in bleibt and '..' not in Path(n).parts and not Path(n).is_absolute()]
    for name in weg:
        (wurzel / name).unlink(missing_ok=True)
    for ordner in ('build', '__pycache__'):
        shutil.rmtree(wurzel / ordner, ignore_errors=True)
    leere_ordner_weg(wurzel, weg)
    if bleibt:
        print(f'{len(bleibt)} eigene oder geänderte Dateien bleiben in {wurzel} liegen:')
        for name in sorted(bleibt)[:20]:
            print('  ' + name)
        if len(bleibt) > 20:
            print(f'  ... und {len(bleibt) - 20} weitere')


BEFEHLE = {f.__name__: f for f in (sichern, kopieren, zusammenfuehren, zurueck, entfernen, retten)}

if __name__ == '__main__':
    for strom in (sys.stdout, sys.stderr):
        strom.reconfigure(encoding='utf-8', errors='replace')
    if len(sys.argv) < 3 or sys.argv[1] not in BEFEHLE:
        sys.exit(__doc__)
    BEFEHLE[sys.argv[1]](*(Path(a).resolve() for a in sys.argv[2:]))
