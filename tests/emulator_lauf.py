"""Läuft mit dem Python von k1520emu: Diskette booten, Befehle eintippen, Bildschirm ausgeben.

    emulator_lauf.py <k1520emu> <maschine> <format> <image.hfe> <befehl>...

CPA_EMU_AUSBAU (JSON): weitere Angaben an den Emulator, z. B. {"drive_types": ["K5601", "none"]}

Ausgabe: JSON-Liste, je Befehl der Bildschirmtext danach (Eintrag 0: nach dem Start).
"""

import json
import os
import sys

wurzel, maschine, format_, image, *befehle = sys.argv[1:]
os.environ.setdefault('K1520_AUDIO', 'stumm')
sys.path.insert(0, wurzel)
from app.core_binding.k1520 import K1520Emulator                                # noqa: E402

EINGABE = 0x01000004                                                            # Qt.Key_Return


def bis(takte, *texte):
    while takte > 0:
        takte -= e.run(400_000)
        for text in texte:
            if text in e.screen_text():
                return text
    sys.exit(f'"{texte[-1]}" erscheint nicht. Bildschirm:\n{e.screen_text()}')


def tippe(text):
    for zeichen in text + '\r':
        taste = EINGABE if zeichen == '\r' else ord(zeichen)
        e.key_press(taste)
        e.run(300_000)
        e.key_release(taste)
        e.run(300_000)


def stelle_uhr():
    """Beantwortet HH:MM. Kommt ENTER zu dicht nach der Frage, kann es verloren gehen: dann nochmal."""
    e.run(2_000_000)
    tippe('1200')
    for _ in range(10):
        e.run(20_000_000)
        if '>' in e.screen_text().split('HH:MM')[-1]:
            return
        tippe('')


def bis_eingabe():
    """Wartet, bis die Eingabe frei ist; ein Warmstart kann ein ganzer Kaltstart sein."""
    ruhig = 0
    for _ in range(100):
        text = e.screen_text().rstrip()
        # Nach einem Kaltstart folgt dem ersten A> noch der Autostart.
        ruhig = ruhig + 1 if text.endswith('>') else 0
        if ruhig == 3:
            return
        if 'HH:MM' in text and '>' not in text.split('HH:MM')[-1]:
            stelle_uhr()
        e.run(2_000_000)
    sys.exit(f'Keine Eingabeaufforderung mehr. Bildschirm:\n{e.screen_text()}')


e = K1520Emulator(machine=maschine, **json.loads(os.environ.get('CPA_EMU_AUSBAU', '{}')))
if not e.mount_disk(0, image, format_, False):
    sys.exit(e.last_error())
e.power_on()
if bis(400_000_000, 'HH:MM', 'A>') == 'HH:MM':          # je nach BIOS: Frage nach der Uhrzeit
    stelle_uhr()
    bis(200_000_000, 'A>')
e.run(2_000_000)
schirme = [e.screen_text()]
for befehl in befehle:
    tippe(befehl)
    e.run(30_000_000)
    bis_eingabe()
    schirme.append(e.screen_text())
json.dump(schirme, sys.stdout)
