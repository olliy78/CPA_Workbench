"""Läuft mit dem Python von k1520emu: Diskette booten, Befehle eintippen, Bildschirm ausgeben.

    emulator_lauf.py <k1520emu> <maschine> <format> <image.hfe> <befehl>...

CPA_EMU_AUSBAU (JSON): weitere Angaben an den Emulator, z. B. {"drive_types": ["K5601", "none"]}
CPA_EMU_LEER: Datei (.hfe) für eine neue, unformatierte Diskette in Laufwerk B, passend zum Laufwerkstyp
CPA_EMU_GESCHUETZT: gesetzt = diese Diskette ist schreibgeschützt
CPA_EMU_PAUSE: Takte nach jeder Antwort (Vorgabe 30000000 = 12 s)
CPA_EMU_ZEILEN: Textzeilen auf dem Schirm (Vorgabe 24)
CPA_EMU_UHR: Antwort auf die erste Frage nach der Uhrzeit: "ESC" oder "WARTEN" (nichts tun).
    PC 1715: beides schaltet auf das andere Bildschirmformat um, danach wird erneut gefragt.

<image.hfe> "-": ohne Diskette, das System startet von der GIDE-Platte und meldet sich mit C>.
<befehl> "programm|antwort|antwort": die Antworten folgen im Abstand von 12 s; ein einzelnes
    Zeichen ohne ENTER, „0x67“ die Taste an diesem Platz der Tastaturmatrix (K7672, K7609).
    „^C“ drückt Strg+C.  „WARTE AUF text“ wartet, bis der Text erscheint, höchstens 200 s Maschinenzeit.
    „DISKETTE RAUS“ und „DISKETTE REIN“ betreffen Laufwerk A.

K8915, PRG 710 und 710-1: Das Lade-ROM wartet auf ENTER (PRG 710: ET).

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
ESC = 0x01000000
PAUSE = int(os.environ.get('CPA_EMU_PAUSE', 30_000_000))


def schirm():
    text = e.screen_text(int(os.environ.get('CPA_EMU_ZEILEN', 24)))
    # Statuszeile des PC 1715 (" A0\\A>…"), solange noch das kleine Format läuft: keine Eingabeaufforderung.
    return '\n'.join('' if '\\A>' in zeile[:8] else zeile for zeile in text.split('\n'))


def bis(takte, *texte):
    while takte > 0:
        takte -= e.run(400_000)
        for text in texte:
            if text in schirm():
                return text
    sys.exit(f'"{texte[-1]}" erscheint nicht. Bildschirm:\n{schirm()}')


def druecke(taste):
    e.key_press(taste)
    e.run(300_000)
    e.key_release(taste)
    e.run(300_000)


def tippe(text):
    for zeichen in text + '\r':
        druecke(EINGABE if zeichen == '\r' else ord(zeichen))


def stelle_uhr():
    """Beantwortet HH:MM. Kommt ENTER zu dicht nach der Frage, kann es verloren gehen: dann nochmal."""
    e.run(2_000_000)
    tippe('1200')
    for _ in range(10):
        e.run(20_000_000)
        if '>' in schirm().split('HH:MM')[-1]:
            return
        tippe('')


def bis_eingabe():
    """Wartet, bis die Eingabe frei ist; ein Warmstart kann ein ganzer Kaltstart sein."""
    ruhig = 0
    for _ in range(100):
        text = schirm().rstrip()
        # Nach einem Kaltstart folgt dem ersten A> noch der Autostart.
        ruhig = ruhig + 1 if text.endswith('>') else 0
        if ruhig == 3:
            return
        if 'HH:MM' in text and '>' not in text.split('HH:MM')[-1]:
            stelle_uhr()
        e.run(2_000_000)
    sys.exit(f'Keine Eingabeaufforderung mehr. Bildschirm:\n{schirm()}')


e = K1520Emulator(machine=maschine, **json.loads(os.environ.get('CPA_EMU_AUSBAU', '{}')))
if image != '-' and not e.mount_disk(0, image, format_, False):
    sys.exit(e.last_error())
if 'CPA_EMU_LEER' in os.environ and not e.create_disk(1, os.environ['CPA_EMU_LEER'], '',
                                                         'CPA_EMU_GESCHUETZT' in os.environ):
    sys.exit(e.last_error())
e.power_on()
if maschine.startswith('k8915'):
    bis(80_000_000, 'Disk on A: ready')
    for _ in range(20):                                 # die Tastatur ist nicht sofort empfangsbereit
        druecke(EINGABE)
        e.run(3_000_000)
        if '<ENTER' not in schirm():
            break
if maschine.startswith('prg710'):
    bis(80_000_000, 'NKM-LOADER')
    for _ in range(5):                                  # 710 sieht vor der Taste erst nach den Laufwerken
        druecke(EINGABE)
        for _ in range(100):
            e.run(400_000)
            if 'NKM' not in schirm():
                break
        if 'NKM' not in schirm():
            break
# Der kleine Bildschirm zeigt im falschen Format nur den Anfang der Startmeldung, dort fehlt „HH:MM“.
prompt = 'C>' if image == '-' else 'A>'
frage = 'Uhrzeit' if 'CPA_EMU_UHR' in os.environ else 'HH:MM'
if bis(400_000_000, frage, prompt) == frage:              # je nach BIOS: Frage nach der Uhrzeit
    if 'CPA_EMU_UHR' in os.environ:
        e.run(2_000_000)
        if os.environ['CPA_EMU_UHR'] == 'ESC':
            druecke(ESC)
            e.run(5_000_000)                            # deutlich unter 10 s (2,458 MHz)
        else:
            e.run(27_000_000)                           # 11 s
        bis(200_000_000, 'HH:MM')
    stelle_uhr()
    bis(200_000_000, prompt)
e.run(2_000_000)
schirme = [schirm()]
for befehl in befehle:
    programm, *antworten = befehl.split('|')
    tippe(programm)
    e.run(30_000_000)
    for antwort in antworten:
        if antwort.startswith('WARTE AUF '):
            bis(500_000_000, antwort[10:])
            continue
        if antwort == 'DISKETTE RAUS':
            e.unmount_disk(0)
        elif antwort == 'DISKETTE REIN':
            e.mount_disk(0, image, format_, False)
        elif antwort == '^C':
            e.key_press(ord('C'), ctrl=True)
            e.run(300_000)
            e.key_release(ord('C'))
        elif antwort.startswith('0x'):
            druecke(0x03000000 | int(antwort, 16))      # TASTE_BASE, app/ui/keyboard_k7672.py
        else:
            druecke(ord(antwort)) if len(antwort) == 1 else tippe(antwort)
        e.run(PAUSE)
    bis_eingabe()
    schirme.append(schirm())
json.dump(schirme, sys.stdout)
