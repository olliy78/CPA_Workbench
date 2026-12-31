# Tests

```sh
.venv/bin/pip install -r requirements-dev.txt
./run_tests.sh              # alles außer kombi und installer
./run_tests.sh schnell      # ohne Bauen und Booten
./run_tests.sh boot         # nur bauen, booten, Befehle eintippen
./run_tests.sh kombi        # Systemoptionen aller Varianten in Kombination
./run_tests.sh installer    # Paket bauen und wirklich installieren (lädt rund 200 MB)
./run_tests.sh abdeckung    # mit Zeilenabdeckung
```

| Datei | Ebene | Prüft |
|-------|-------|-------|
| `test_konfiguration.py` | schnell | Kconfig, `.config`; jede Option jeder Variante überlebt Schreiben in die `.mac` und Zurücklesen |
| `test_builder.py` | schnell | Build-Engine ohne Bau: Werkzeugsuche, Schreibwege mit Ersatzprogrammen, Fehlertexte |
| `test_oberflaeche.py` | schnell, `bau` | Hauptfenster ohne Bildschirm, bedient mit Maus und Tasten; Kürzel und Handbuch stimmen überein |
| `test_regeln.py` | schnell, `bau` | Gesperrte Optionen, Abhängigkeiten, Schreibweisen; Korrektur der BIOS-Länge |
| `test_kombinationen.py` | `kombi` | Jedes Paar zulässiger Optionen jeder Variante wird gebaut, gestartet und schreibt eine Datei. Die Liste entsteht aus der `Kconfig.system`. Eine RAM-Floppy steckt im Emulator und wird beschrieben und gelesen, `gide_a5120` liest auch von der Platte |
| `test_bau_und_boot.py` | `bau`, `boot` | Echter Bau aller Varianten; Kaltstart im Emulator, dann `DIR`, `SAVE`, `REN`, `ERA`. PC 1715: Bootkopf, RAF als Laufwerk M:, Wechsel des Bildschirmformats. K8915: beide Generationen, Ladekopf, Tastatur, RAF. PRG 710 und 710-1: Bootsektor, Tastatur, RAF |
| `test_format.py` | `bau`, `boot`, `kombi` | `FORMAT.COM`: Startdisketten aller Rechner auf leeren Disketten erzeugen und davon starten; Abbruch, fehlende und geschützte Diskette. `kombi`: jedes Format am A5120 und K8915, geprüft mit dem Disktool |
| `test_paket.py` | schnell, `installer` | Update und Deinstallation ohne Datenverlust, Riegel vor dem Löschen, Paketinhalt |

## Regeln

- Kein Test ändert den Arbeitsbaum: `projekt` ist eine Kopie, die Einstellungen liegen in `tmp_path`.
- Die Tests laufen parallel, also keine festen Dateinamen in `/tmp`.
- Ein unerwartetes Meldungsfenster lässt den Test scheitern, statt ihn anzuhalten. Wer eines erwartet, ersetzt `QMessageBox.question` selbst.
- `gebaut(variante)` baut je Prozess einmal. Tests damit brauchen `je_variante(...)`, sonst wird mehrfach gebaut.

## Eine Änderung an CP/A testen

1. Test zuerst: in `test_boot_und_ccp` einen Befehl und die erwartete Antwort ergänzen, oder für Neues einen eigenen Test mit `gebaut` und `emulator_lauf.py` anlegen.
2. Quelle ändern (CRLF-Zeilenenden), `./run_tests.sh boot`.

## Was die Tests nicht abdecken

- Echte Laufwerke und Greaseweazle-Hardware.
- Funktion von Karten, die der Emulator nicht kennt (Speicherschutz, PIO-Drucker, EM256 am PC 1715): Das System startet ohne sie, mehr ist nicht belegt.
- Farben und das Format 64×32 der Farbkarte: Geprüft wird nur der Text bei 80×24 Zeichen.
- Das Aussehen der Oberfläche; geprüft wird, was sie tut.
- `readDiskUI`/`writeDiskUI` (Tkinter): Sie werden durch das k1520DiskTool abgelöst.
