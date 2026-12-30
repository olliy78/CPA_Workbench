#!/usr/bin/env python3
"""Baut die rekonstruierten CP/A-Module mit M80 (cparun) und vergleicht sie mit prebuilt/.

Verglichen wird der Inhalt des REL-Bitstroms bis zum Dateiendesatz.  Dahinter
steht im letzten 128-Byte-Satz nur zufaelliger Pufferinhalt von M80; der weicht
bei zwei Modulen ab und hat keine Bedeutung.
"""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(os.path.dirname(HIER))
sys.path.insert(0, os.path.join(WURZEL, 'tools'))
from cpa_builder import CPABuilder  # noqa: E402

# Zuordnung aus dem Builder: Quelle -> Module in prebuilt/
MODULE = {}
for _variante, _quellen in CPABuilder.MODULE_SOURCES.items():
    for _modul, _quelle in _quellen.items():
        MODULE.setdefault(_quelle, []).append(f'{_variante}/{_modul}.erl')

def nutzbits(daten):
    """REL-Bitstrom bis einschliesslich Dateiendesatz (Typ 15) als Bitfolge."""
    bits = ''.join(f'{b:08b}' for b in daten)
    p = 0
    while True:
        if bits[p] == '0':
            p += 9
        elif bits[p + 1:p + 3] != '00':
            p += 19
        else:
            typ = int(bits[p + 3:p + 7], 2)
            p += 7
            if typ == 15:
                return bits[:p]
            if 5 <= typ <= 14:
                p += 18
            if typ <= 7:
                p += 3 + 8 * int(bits[p:p + 3], 2)
            if typ == 14:
                p = (p + 7) // 8 * 8

def baue(quelle):
    name = os.path.splitext(os.path.basename(quelle))[0]
    cparun = os.path.join(WURZEL, 'tools', 'cparun' + ('.exe' if os.name == 'nt' else ''))
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(os.path.join(WURZEL, 'tools', 'm80.com'), tmp)
        shutil.copy(os.path.join(WURZEL, quelle), tmp)
        aus = subprocess.run([cparun, 'm80', f'{name}.erl={name}'], cwd=tmp, timeout=120,
                             stdin=subprocess.DEVNULL, capture_output=True).stdout.decode('latin1')
        if 'No Fatal error' not in aus:
            raise RuntimeError(f'{name}: {aus}')
        with open(os.path.join(tmp, name + '.erl'), 'rb') as f:
            return f.read()

def main():
    fehler = 0
    with ThreadPoolExecutor(4) as pool:
        gebaut = dict(zip(MODULE, pool.map(baue, MODULE)))
    for name, ziele in MODULE.items():
        for ziel in ziele:
            with open(os.path.join(WURZEL, 'prebuilt', ziel), 'rb') as f:
                soll = f.read()
            if gebaut[name] == soll:
                text = 'Datei bitgleich'
            elif nutzbits(gebaut[name]) == nutzbits(soll):
                text = 'Inhalt gleich (nur Pufferrest hinter dem Dateiende anders)'
            else:
                text, fehler = 'VERSCHIEDEN', fehler + 1
            print(f'{os.path.basename(name):12} {ziel:28} {text}')
    return 1 if fehler else 0

if __name__ == '__main__':
    sys.exit(main())
