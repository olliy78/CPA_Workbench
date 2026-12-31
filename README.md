# CPA Workbench

[![License: MIT](https://img.shields.io/github/license/olliy78/CPA_Workbench)](./LICENSE)
[![Latest Release](https://img.shields.io/github/v/release/olliy78/CPA_Workbench)](https://github.com/olliy78/CPA_Workbench/releases)

This project provides a configuration and build tool for the CPA operating system, targeting classic East German computers of the K1520 series and the PC1715. It enables flexible selection of system variants, hardware options, and build parameters for reproducible builds and disk images. Note: The software and documentation are primarily in German, and it is assumed that there are probably no non-German-speaking users for this tool.

> **Hinweis:** Die Software und Dokumentation sind vollständig auf Deutsch gehalten.

## Tool zur Konfiguration des CPA Betriebssystems für Rechner der K1520-Reihe und des PC1715

Dieses Projekt stellt ein Konfigurationswerkzeug bereit, mit dem das CPA-Betriebssystem für verschiedene Rechner der K1520-Reihe und den PC1715 flexibel angepasst und gebaut werden kann. Über ein grafisches Menüsystem lassen sich Systemvarianten, Hardwareoptionen und Build-Parameter komfortabel auswählen und in reproduzierbaren Builds umsetzen.

Das CPA-Betriebssystem wurde ursprünglich in den 1980er Jahren für verschiedene 8-Bit-Computer entwickelt und jeweils an die spezifische Hardware angepasst. Daher existieren unterschiedliche Varianten im Quelltext, die sich im Detail durch Anpassungen an die Hardware und die im System verbauten EPROMs (Firmware) unterscheiden. In jüngerer Zeit wurden zudem inoffizielle Erweiterungen geschaffen, um neue oder geänderte Hardware zu unterstützen und die Funktionalität zu erweitern.

![CPA Workbench Systemkonfiguration und Build-Ausgabe](doc/syskonfig_buildausgabe.png)
*Systemkonfiguration (oben) und Assembler-/Linker-Ausgabe während des Builds (unten)*

Durch die automatisierte Erstellung und das Schreiben von bootfähigen Systemdisketten oder Images für Diskettenemulatoren wird der Aufwand für das Testen und die Inbetriebnahme neuer Varianten erheblich reduziert.

## Versionshistorie

### Version 0.4.0

- Neue Oberfläche auf Basis von Qt (PySide6)
- Installer für Linux und Windows, die alles Nötige mitbringen; die Workbench lädt selbst nichts mehr nach
- CPABAS, CCP und BDOS werden aus rekonstruierten Quellen gebaut, Systemdisketten mit dem k1520DiskTool
- `cparun` rund siebenmal schneller, ein Bau dauert Sekunden
- Fehler beim Assemblieren brechen den Bau ab

### Version 0.3.0

**Status:** Beta-Version für öffentliche Tests

**Änderungen gegenüber Version 0.2.0:**

- **CP/M-Emulator `cparun`:** In C++ geschrieben, Quelltext im Projekt enthalten. Läuft als `cparun` (Linux) bzw. `cparun.exe` (Windows) direkt aus dem `tools/`-Ordner
- **Neue Zusatztools:** `readDiskUI.py` (Disketten einlesen und Dateien extrahieren) und `writeDiskUI.py` (Disketten-Image erstellen und auf Diskette schreiben) als eigenständige GUI-Tools
- **Greaseweazle-Integration verbessert:** Live-Ausgabe während `gw read`/`gw write`, kein Timeout mehr
- **Format-Beschreibungen:** Die Combobox für das Diskettenformat zeigt nun den Kommentar aus der `diskdefs`-Datei als Beschreibung an
- **Option „Temporäre .img löschen":** Beide Disk-Tools können die temporäre Image-Datei nach der Operation auch behalten

### Version 0.2.0

**Status:** Beta-Version für öffentliche Tests

**Änderungen gegenüber Version 0.1.0:**

- Diverse Fehlerbeseitigungen und Stabilitätsverbesserungen
- CP/A Quelltext: Originaldateien wiederhergestellt
- Optimierungen am Build-Prozess und der Systemkonfiguration

### Version 0.1.0

**Status:** Initiale Version – erste öffentliche Version mit grundlegender Build-Funktionalität.

## Variante `bc_a5120_920615` (älterer CP/A-Stand für A5120)

BIOS-Stand vom 15.06.1992, laut Startmeldung zuletzt von J. Felgentreu geändert. Grundlage ist CP/A von 1987, also ein älterer Stand
als `bc_a5120` (25.09.1989); 1991/92 kamen eigene Anpassungen dazu. Es fehlen unter anderem die RAM-Floppys RAF und NANOS-RAF und der
Warmstart mit `@CCP.COM`. Die Einstellungen der `BIOP.MAC` stehen im Systemmenü.
Bis Version 0.4.0 hieß die Variante irreführend `pc_1715_870330`; auf dem PC 1715 läuft sie nicht.

## Variante `pc_1715` (CP/A für PC 1715)

CP/A-Stand vom 24.05.1988 mit den RAM-Floppys RAF und EM256. Gegenüber dem Original geändert:

- Bildschirmformat bei der Frage nach der Uhrzeit umschalten (ESC oder Zeitablauf), übernommen aus dem Stand vom 03.01.1989
- RAF ohne Paritätsprüfung und mit schnellem Einrichten übersetzt wieder, übernommen aus `bc_a5120` (Fassung vom 14.01.1989)
- Das Textfeld der Statuszeile ist immer 17 Zeichen lang, auch bei kürzerem Text, denn dort erscheinen auch die BIOS-Meldungen

OSS, Umlaute und die PIO-Drucker 1152 und 1154 fehlen im Systemmenü, weil die Quellen dafür unvollständig sind.

## Variante `gide_a5120` (GIDE-CP/A für A5120 / K8924)

CP/A von Klaus Wilfling (Stand 31.07.2025) mit **fest im BIOS eingebautem GIDE-Treiber** (bis 8 Laufwerke zu 8 MB, Plattenformat nach
Heiko Poppe), RTC 72421 der GUN-Karte, Farb-BWS (Heiko Poppe) oder K7024. Im Systemmenü stehen die Einstellungen der
`SETUP.MAC` (Bildschirmkarte, Laufwerke, GIDE, Uhr) und der `bios.mac` (Laufwerkstypen, RAM-Floppy, Autostart, Drucker, Startfarbe). Beim Bauen entsteht zusätzlich
`build/k2526ul4.bin`, der **Urlader-EPROM** für die ZRE K2526 (2708), mit dem der A5120 nach der Diskette von der GIDE-Platte bootet
(Quelle `src/gide_a5120/urlader/`). Das System schreibt `SYSWRCPA.COM` in die Systemspuren des ersten GIDE-Laufwerks; die Werkzeuge liegen
in `additions/gide_a5120/`. Der Bau ist bitgleich zu den Originaldateien (`@os.com`, `k2526ul4.bin`).

## Varianten `cpa_a5120`, `cpa_pc1715`, `cpa_k8915` und `cpa_prg710` (gemeinsame Quellen)

Gemeinsamer Quellbaum für A5120, PC 1715, K8915 und PRG 710/710-1. Fertig sind
der A5120 (`bc_a5120` mit Fehlerkorrekturen; GIDE-Platte, Uhrenbaustein und Farbkarte aus `gide_a5120` sowie die Tastatur K7672.03
aus dem Stand von 1992 sind zuschaltbar), der PC 1715 (derselbe Kern vom 25.09.1989 mit den Treibern aus `pc_1715`), der K8915 der Generationen 2 und 3 sowie PRG 710 und 710-1 (das Gerät ist im Systemmenü wählbar). K8915 und PRG sind nur im Emulator geprüft. Auf jeder Diskette liegt ein passendes `FORMAT.COM`, das Datendisketten, MS-DOS-Disketten und startfähige Systemdisketten anlegt. Aufbau, Korrekturen, Reihenfolge und bekannte Fehler: [doc/gemeinsame_quellen.md](doc/gemeinsame_quellen.md).

## Installationsanleitung

Der Installer richtet alles ein, was die Workbench braucht: ein eigenes Python mit Qt, Greaseweazle für echte Laufwerke und SCP-Images, die CP/A-Quellen und die Build-Werkzeuge. Am System ändert er nichts, Administratorrechte sind nicht nötig. Er lädt einmalig rund 200 MB; die Installation belegt etwa 400 MB. Im laufenden Betrieb lädt die Workbench nichts nach.

Alles liegt in **einem Ordner, in dem man auch arbeitet**: Die Workbench schreibt die Konfiguration in die Quellen unter `src/`, und dort kann man CP/A selbst ändern. Ein Update behält eigene Änderungen. Hat auch die neue Version dieselbe Datei geändert, gilt die neue, und die eigene liegt danach im Unterordner `Eigene Fassungen`.

### Linux

Voraussetzung ist ein Linux auf x86_64 mit grafischer Oberfläche.

```sh
tar xzf cpa-workbench-<version>-linux-x86_64.tar.gz
cd cpa-workbench-<version>-linux-x86_64
./install.sh
```

Vorgeschlagen wird `~/CPA_Workbench`; `--prefix ORDNER` wählt einen anderen Ort, `--no-shortcut` lässt den Startmenü-Eintrag weg. Danach startet die Workbench über das Startmenü oder mit `cpa-workbench`. Dieselben Befehle mit einem neueren Paket aktualisieren sie.

Entfernen: `~/CPA_Workbench/bin/uninstall.sh`. Eigene und geänderte Dateien bleiben liegen, mit `--purge` verschwinden auch sie.

### Windows

Voraussetzung ist Windows 10 (Version 1809) oder neuer, 64 Bit. `cpa-workbench-<version>-win-x64-setup.exe` ausführen; danach startet die Workbench über das Startmenü. Entfernt wird sie über die Windows-Einstellungen; geänderte Quellen bleiben dabei im Ordner `Eigene Fassungen` erhalten.

### Aus dem Git-Repository

Für die Entwicklung, und für macOS der einzige Weg. Benötigt wird Python 3.10 oder neuer:

```sh
git clone https://github.com/olliy78/CPA_Workbench
cd CPA_Workbench
python3 -m venv .venv                               # Debian/Ubuntu: Paket python3-venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -r requirements-gw.txt        # nur für echte Laufwerke und SCP
./run_workbench.sh
```

Unter Windows heißt es `python -m venv .venv`, `.venv\Scripts\pip install …` und `run_workbench.bat`.

Unter macOS müssen `cparun` (Quelltext in `tools/emulator/`), das k1520DiskTool (Quelltext in [k1520emu](https://github.com/olliy78/k1520emu)) sowie `cpmcp` und `cpmls` selbst übersetzt werden; beigelegt sind nur Programme für Linux und Windows.

### Beigelegte Programme

- **`cparun`** – CP/M-Emulator für M80 und LINKMT, Quelltext in `tools/emulator/`
- **k1520DiskTool** (`tools/k1520disktool`) – baut die Systemdisketten
- **`cpmcp` und `cpmls`** – nur noch für `readDiskUI`/`writeDiskUI`. Das Debian-Paket `cpmtools` ist kein Ersatz: Es kommt mit den hier verwendeten Diskettenformaten nicht zurecht.

## Verzeichnisstruktur

```
CPA_Workbench/
├── cpa_workbench.py      – Hauptprogramm (startet die GUI)
├── app/                  – Oberfläche (PySide6/Qt)
├── tests/                – Tests: Konfiguration, Build, Oberfläche, Boot im Emulator
├── requirements.txt      – Python-Pakete der Oberfläche
├── run_workbench.sh / .bat – Starter für eine Git-Arbeitskopie
├── run_tests.sh          – Tests starten
├── packaging/            – Installer für Linux und Windows
├── diskdefs              – CP/M-Dateisystem-Definitionen (cpmtools-Format)
├── cpaFormates.cfg       – Physikalische Diskettengeometrien (Greaseweazle-Format)
├── src/                  – Quelltexte für BIOS, Makros und Systemteile
│   ├── _cpa/             – gemeinsame Quellen aller Rechner (keine Variante)
│   └── <systemvariante>/ – z.B. bc_a5120/ oder pc_1715/
├── prebuilt/             – Vorgefertigte Systemteile (BDOS.ERL, CCP.ERL, bootsec.bin …)
│   └── <systemvariante>/
├── config/               – Konfigurations-Skripte und Kconfig-Dateien
│   └── <systemvariante>/
│       ├── Kconfig.system
│       └── Makefile
├── additions/            – Dateien, die auf jede Systemdiskette kopiert werden
│   └── <systemvariante>/ – Systemvariantenspezifische Zusatztools
├── tools/                – Build- und Hilfswerkzeuge
│   ├── cparun            – CP/M-Emulator (Linux)
│   ├── cparun.exe        – CP/M-Emulator (Windows)
│   ├── cparun_src/       – C++-Quelltext von cparun
│   ├── k1520disktool(.exe) – k1520DiskTool: Disketten-Images anlegen, füllen, prüfen
│   ├── formats.yaml      – Formatkatalog des k1520DiskTool
│   ├── cpmcp / cpmcp.exe – CP/M-Dateikopier-Tool
│   ├── cpmls / cpmls.exe – CP/M-Dateilisten-Tool
│   ├── m80.com           – Macro-Assembler (CP/M-Programm)
│   ├── linkmt.com        – Linker (CP/M-Programm)
│   ├── readDiskUI.py     – GUI: Disketten einlesen / Dateien extrahieren
│   ├── writeDiskUI.py    – GUI: Disketten-Image erstellen und schreiben
│   ├── extract_files     – Kommandozeilen-Tool zum Extrahieren von Dateien
├── build/                – Build-Artefakte und temporäre Dateien
└── doc/                  – Dokumentation und Screenshots
```

## Build-System Übersicht

Das CPA Workbench Build-System bietet eine grafische Benutzeroberfläche (GUI) zur Konfiguration und zum Bau des CPA-Betriebssystems. Es basiert vollständig auf Python.

### Starten der CPA Workbench

Installiert: über das Startmenü oder mit `cpa-workbench`. In einer Git-Arbeitskopie: `./run_workbench.sh` (Windows: `run_workbench.bat`).

Es öffnet sich ein Fenster mit Menü, Symbolleiste und drei Tabs; darunter liegt das Protokoll mit den Ausgaben von Assembler und Linker. Das Protokoll lässt sich verschieben, ablösen und mit `F8` ausblenden. Größe und Aufteilung des Fensters merkt sich die Workbench.

| Taste | Wirkung |
|-------|---------|
| `Strg+B` | Bauen |
| `Strg+S` | Konfiguration in die `.mac`-Dateien schreiben |
| `Strg+L` | Protokoll leeren |
| `F8` | Protokoll ein- und ausblenden |
| `F1` | Dieses Handbuch |
| `Strg+Q` | Beenden |

### Tab 1: Systemvariante

Im ersten Tab wird die gewünschte Systemvariante ausgewählt (z.B. BC A5120 oder PC1715). Die Varianten werden automatisch aus dem Ordner `src/` erkannt. Zu jeder Variante wird (sofern vorhanden) der Inhalt der `about.txt` als Beschreibung angezeigt.

Beim Wechsel der Variante werden die aktuellen Konfigurationswerte automatisch aus den Assembler-Quelldateien ausgelesen.

### Tab 2: Systemkonfiguration

Im zweiten Tab können Hardwaredetails und Systemoptionen konfiguriert werden. Der Inhalt dieses Tabs wird dynamisch aus der Datei `config/<systemvariante>/Kconfig.system` geladen und ändert sich mit der gewählten Variante. Je nach Variante stehen folgende Konfigurationskategorien zur Verfügung:

- **Hardwarevariante:** Geräteversion, Prozessortakt, CPU-Typ, Floppy-Karte, Bildschirm-Karte, RAM-Größe
- **RAM Disk Optionen:** OSS, EM256, MKD256, RAF (Paritätsprüfung), NANOS (Zahl und Adressen der Karten)
- **Diskettenlaufwerke:** Typ, Format und Prüflesen für Laufwerk A–D, Größe des Diskettenpuffers
- **Systemstart:** Autoexec-Befehl, Kaltstart/Reset-Verhalten, Herkunft des Kommandoprozessors beim Warmstart
- **Systemfunktionen:** Uhr und Datum, Formaterkennung, Monitor, Umlaute usw.
- **Tastatur:** Typ bei mehrdeutiger Kennung
- **Serielle Schnittstellen:** Drucker 1/2, Koppelschnittstelle mit Adressen und Parametern

Rechts neben jeder Option steht ihre Erklärung. Änderungen landen sofort in `.config`, in die Assembler-Quellen aber erst mit **Patch .mac** oder **Bauen**.

Für die drei A5120-Varianten prüft die Workbench, was zusammen funktioniert. Optionen, für die in den Quellen etwas fehlt oder die nicht starten, sind sichtbar, aber gesperrt; der Grund steht daneben. Passt eine Kombination nicht (z. B. BIOS-Monitor ohne STOP-Taste) oder ist ein Wert falsch geschrieben (Portadressen wie `5eh`, `0ch`), erscheint sofort eine Meldung, und gebaut wird erst nach der Korrektur.

### Tab 3: Build-Optionen

Im dritten Tab wird das Build-Ziel festgelegt:

| Option | Beschreibung |
|--------|-------------|
| **Nur @OS.COM bauen** | Erstellt nur das Betriebssystem im `build/`-Verzeichnis |
| **Diskettenimage als *.img** | Erstellt ein CP/M-kompatibles Diskettenimage |
| **Diskettenimage als *.hfe** | Erstellt ein HFE-Image für Diskettenemulatoren |
| **Diskettenimage als *.scp** | Erstellt ein SCP-Image |
| **Auf Laufwerk schreiben** | Schreibt das Image direkt auf eine physikalische Diskette (Greaseweazle nötig) |

Zusätzlich kann gewählt werden:

- **Clean vor Build:** Löscht alte Build-Artefakte vor dem Bauen
- **Diskettentyp:** 780 kByte (A5120 mit Bootspuren), 800 kByte (PC1715) oder 780 kByte (K8915 und PRG 710). Er muss zur Variante passen, sonst wäre die Diskette nicht bootfähig. Die Workbench warnt gleich bei der Auswahl, der Build bricht ab.

### Auf Laufwerk schreiben

Das Ziel baut die Diskette und schreibt sie über einen Greaseweazle auf die eingelegte Diskette. **Deren bisheriger Inhalt geht verloren**; die Workbench fragt vorher nach. Jede Spur wird zur Kontrolle zurückgelesen; die Diskette darf unformatiert sein.

Geschrieben wird mit `gw`, das der Installer mitbringt. Ist [k1520emu](https://github.com/olliy78/k1520emu) in einer Version mit dem Befehl `write-image` (neuer als 0.4.0) vorhanden, übernimmt stattdessen dessen DiskTool. Gesucht wird es im Nachbarordner `../a5120emu` (Quellbaum), in `~/K1520emu` und unter Windows in den Vorgabeordnern des Installers. Liegt es woanders, die Umgebungsvariable `K1520_HOME` auf seinen Ordner setzen.

### Build starten

Über die Symbolleiste oder das Menü „Build":

- **Patch .mac** – Schreibt die Systemkonfiguration in die Assembler-Quellen, ohne zu bauen
- **Clean** – Leert das `build/`-Verzeichnis
- **Bauen** – Speichert die Konfiguration, patcht die Assembler-Quellen und führt den vollständigen Build aus

**Build-Ordner** öffnet die Ergebnisse, **DiskTool** startet das k1520DiskTool aus [k1520emu](https://github.com/olliy78/k1520emu) mit dem gebauten `build/cpadisk.img`, falls es installiert ist (gesucht wird wie unter „Auf Laufwerk schreiben").

Der Verlauf steht im Protokoll. Während des Builds sind die Tabs gesperrt, weil Änderungen dort die Quellen verändern würden.

Assembler-Quellen (`.mac`) brauchen CRLF-Zeilenenden: M80 überliest Dateien mit reinen LF-Zeilenenden. Der Build erkennt das und bricht mit einer Meldung ab.

### Build-Prozess im Detail

Der Build-Prozess umfasst folgende automatische Schritte:

1. `build/`-Verzeichnis vorbereiten (optional: bereinigen)
2. `.mac`-Quelldateien und `.erl`-Prebuilt-Dateien ins `build/`-Verzeichnis kopieren; CPABAS, CCP und BDOS aus den rekonstruierten Quellen in `tools/rekonstruktion/` assemblieren
3. Assembler-Quellen mit den konfigurierten Werten patchen
4. BIOS-Quelle mit `cparun m80` assemblieren (erzeugt Listing und `.erl`-Datei)
5. Ladeadresse `/p:` aus dem Assembler-Log extrahieren
6. Mit `cparun linkmt` zu `@OS.COM` linken
7. Diskette mit Bootsektor (`bootsec.bin`) anlegen (falls Diskettenimage gewählt)
8. `@OS.COM` und Zusatzdateien aus `additions/` kopieren (bei gleichem Namen gilt die Datei der Variante), Dateisystem prüfen
9. Optional: Image in HFE/SCP konvertieren oder auf Diskette schreiben

`cparun` (bzw. `cparun.exe` unter Windows) ist ein in C++ geschriebener CP/M-Emulator, dessen Quelltext im Projekt enthalten ist.

### Konfigurationsdatei `.config`

Die gesamte Konfiguration wird in der Datei `.config` im Projektverzeichnis gespeichert. Das Format entspricht dem Kconfig-Standard und kann auch manuell bearbeitet werden.

## Zusatztools: readDiskUI und writeDiskUI

Über die Menüleiste der CPA Workbench (Menü „Werkzeuge") sind zwei eigenständige GUI-Tools erreichbar. Sie brauchen `tkinter` (Debian/Ubuntu: `sudo apt install python3-tk`); dasselbe und mehr kann das k1520DiskTool.

### readDiskUI – Disketten einlesen

`tools/readDiskUI.py` ermöglicht das Einlesen von CP/M-Disketten und das Extrahieren von Dateien:

- **Quelle:** Image-Datei (`.img`, `.hfe`, `.scp`) oder physische Diskette über Greaseweazle
- **Disketteninhalt anzeigen:** Listet alle Dateien auf der Diskette auf
- **Dateien extrahieren:** Kopiert alle Dateien in ein wählbares Zielverzeichnis
- HFE/SCP-Images werden automatisch in ein temporäres `.img` konvertiert
- Diskettenformat aus `diskdefs` wählbar – mit Beschreibungstext pro Format
- Option: Temporäre `.img`-Datei nach der Operation löschen oder behalten

```sh
python3 tools/readDiskUI.py
```

### writeDiskUI – Disketten erstellen

`tools/writeDiskUI.py` erstellt aus einem Ordner voller Dateien ein CP/M-Disketten-Image und schreibt es optional auf eine physische Diskette:

- **Quelle:** Beliebiges Verzeichnis mit zu schreibenden Dateien
- **Ausgabe:** `.img`, `.hfe` oder `.scp`-Datei oder direkt auf Diskette (Greaseweazle)
- Vorschau der Quelldateien mit Größenangaben
- Temporäres Image mit CP/M-Standard (0xE5) vorgefüllt
- Diskettenformat aus `diskdefs` wählbar – mit Beschreibungstext pro Format
- Option: Temporäre `.img`-Datei nach der Operation löschen oder behalten

```sh
python3 tools/writeDiskUI.py
```

## Diskettenformate: diskdefs und cpaFormates.cfg

Die Diskettenformate für das Erstellen von Images und das Einlesen von Disketten sind in zwei Dateien beschrieben:

- **`diskdefs`**: CP/M-Dateisystem-Definitionen (Sektorgröße, Anzahl der Tracks, Verzeichnisstruktur). Wird von cpmtools (`cpmcp`, `cpmls`) in `readDiskUI` und `writeDiskUI` verwendet.
- **`cpaFormates.cfg`**: Physikalische Diskettengeometrie und Aufzeichnungsverfahren (Zylinder, Köpfe, MFM-Codierung). Wird von Greaseweazle in `readDiskUI`, `writeDiskUI` und bei den Build-Zielen SCP und Laufwerk verwendet.

Die Systemdisketten des Builds verwenden dagegen den Formatkatalog des k1520DiskTool (`tools/formats.yaml`).

Beide Dateien können angepasst werden, wenn z.B. Disketten von anderen Systemen gelesen oder für andere Formate Images erstellt werden sollen.

### Diskettenformate im Überblick

#### 800 kByte – PC1715 (`cpa800`)

- 80 Zylinder, 2 Köpfe (Double Side)
- 5 Sektoren à 1024 Bytes pro Track
- Keine separaten Bootspuren; bootfähig durch spezielle Einträge in der Directory Allocation Table

#### 780 kByte – BC A5120 (`cpa780`)

- 80 Zylinder, 2 Köpfe (Double Side)
- Bootspuren: Spuren 0–2 mit 26 Sektoren à 128 Bytes
- Datenspuren: 5 Sektoren à 1024 Bytes
- Separate Bootspuren am Anfang der Diskette

#### 780 kByte – K8915 und PRG 710 (`scpx8915_ds80_5x1024_boot`)

- 80 Zylinder, 2 Köpfe (Double Side)
- 5 Sektoren à 1024 Bytes pro Track, auch auf den Bootspuren
- Zylinder 0 und 1 enthalten das System

### bootsec.bin

Für die Erstellung bootfähiger Images wird die Datei `bootsec.bin` aus dem jeweiligen `prebuilt/<systemvariante>/`-Ordner verwendet. Die Build-Engine schreibt sie automatisch an die korrekte Stelle im Diskettenimage. Beim PC 1715 trägt sie vorher die Länge von `@os.com` in den Bootkopf ein (`build/bootsec.bin`), denn der Urlader lädt genau so viele Sätze, wie dort stehen. Für K8915 und PRG 710 entsteht die Datei ganz beim Bauen, denn dort liegt das System selbst in den Bootspuren.

## Zusatztool: extract_files (Kommandozeile)

Das Skript `tools/extract_files` extrahiert alle Dateien aus einem CP/M-Diskettenimage oder direkt von einer Diskette (über Greaseweazle) in einen neuen Unterordner.

```sh
tools/extract_files [-t FORMAT] -f <disk_image.img> | -g <DiskName>
```

| Parameter | Beschreibung |
|-----------|-------------|
| `-t FORMAT` | Dateisystemformat für cpmtools (Standard: `cpa800`) |
| `-f FILE` | Image-Datei einlesen (`.img`) |
| `-g DiskName` | Diskette mit Greaseweazle einlesen (legt `DiskName.img` temporär an) |
| `-h` | Hilfe anzeigen |

Die extrahierten Dateien werden im Ordner `Disketten/<ImageName>/` abgelegt. Um sie auf neue Disketten zu übernehmen, können sie in den `additions/`-Ordner (ggf. systemvariantenspezifischen Unterordner) kopiert werden.

## Erweiterte Möglichkeiten für Entwickler

### Eigene Systemvariante anlegen

1. **Verzeichnisse anlegen:**
   - `src/<neue_variante>/` – Quelltexte (z.B. von `src/bc_a5120/` kopieren)
   - `prebuilt/<neue_variante>/` – Vorgefertigte Systemteile (BDOS.ERL, CCP.ERL, bootsec.bin); BDOS, CCP und CPABAS können stattdessen über `MODULE_SOURCES` in `tools/cpa_builder.py` aus Quellen gebaut werden
   - `config/<neue_variante>/Kconfig.system` – Konfigurationsdatei
   - `additions/<neue_variante>/` – Systemspezifische Zusatztools

2. **Kconfig.system anpassen:**

   Jede Option enthält einen Datentyp und einen Symbolnamen, der in der `.mac`-Datei verwendet wird:

   | Typ | Bedeutung |
   |-----|-----------|
   | `bool` | Ein-/Ausschalter |
   | `hexstring` | Hexadezimalwert (z.B. I/O-Adresse) |
   | `string` | Freitext (z.B. Autoexec-Kommando) |
   | `LABEL=+2000` | `bool`, der einen Zuschlag auf den Wert einer anderen Option addiert (Prüflesen im Laufwerkstyp) |

   Beispiele:

   ```kconfig
   config SYSTEM_RAMDISK_RAF
       bool "RAF-Karte (raf=1)"
       help
           source=bios.mac oss=0 em256=0 raf=1
           Nutzt mindestens eine RAF-Karte (max. 4, je 2 MB) als RAM-Floppy 'M:'.

   config SYSTEM_SERIAL_TTYDAT
       string "ttydat (Daten-Adresse Drucker 1)"
       help
           source=bios.mac ttydat=hexstring
           Datenadresse für Drucker 1. Mögliche Anschlüsse: 0Ch, 0Dh, 14h, 15h …
   ```

   Was nicht funktioniert, lässt sich vor `help` angeben. Die Oberfläche sperrt oder meldet es, der Build bricht ab (`tools/cpa_regeln.py`):

   | Zusatz | Bedeutung |
   |--------|-----------|
   | `gesperrt "Grund"` | Option ist nicht wählbar |
   | `braucht NAME "Grund"` | nur zusammen mit der Option NAME |
   | `nicht_mit NAME "Grund"` | nicht zusammen mit der Option NAME |
   | `ohne_braucht NAME "Grund"` | ist die Option aus, muss NAME an sein |
   | `pruefe port` | Schreibweise eines Textfeldes: `port`, `nanos`, `byte`, `autostart`, `schnittstelle`, `uc1`; `schnittstelle_alle` für die gemeinsamen Quellen, `schnittstelle015` und `uc101` für Quellen ohne die Treiber 3 und 6 bis 8 |

   Wer einen Fehler in den Quellen behebt, entfernt die Zeile und prüft mit `./run_tests.sh kombi`.

3. **Build starten:** Workbench öffnen und neue Variante im Tab „Systemvariante" auswählen.

**Tipp:** Starte mit einer Kopie einer lauffähigen Variante (z.B. `bc_a5120`) und passe die Dateien schrittweise an.

### Tests

```sh
.venv/bin/pip install -r requirements-dev.txt
./run_tests.sh              # rund eine halbe Minute
```

Die Tests bauen jede Variante, starten die Disketten von A5120, PC 1715, K8915 und PRG 710 im Emulator [k1520emu](https://github.com/olliy78/k1520emu) (Nachbarordner `../a5120emu` oder `K1520_HOME`) und geben dort CP/A-Befehle ein. Wer an den CP/A-Quellen arbeitet, startet nur diesen Teil mit `./run_tests.sh boot`; `./run_tests.sh kombi` baut und startet die Systemoptionen aller Varianten in allen Paarungen (dauert, mit `-k pc_1715` nur für eine). Mehr dazu in [tests/README.md](tests/README.md).

### Installer bauen

`packaging/paket_bauen.py linux` und `packaging/paket_bauen.py windows` legen die Pakete in `dist/` ab. Mehr dazu in [packaging/README.md](packaging/README.md).

### Hinweise zum Build-System

- Die Build-Engine (`tools/cpa_builder.py`) erkennt die Hauptquelldatei automatisch anhand der `Kconfig.system`-Einträge oder des Dateisystems (`biop.mac` hat Priorität vor `bios.mac`).
- Die Ladeadresse für den Linker wird automatisch aus der M80-Assembler-Ausgabe extrahiert.
- Das BIOS schätzt seine Länge aus den gewählten Optionen. Reicht die Schätzung nicht, vergrößert die Build-Engine `biosln` in der Kopie unter `build/` und übersetzt noch einmal; sonst überschriebe der Code die Interruptvektoren.
- Die CP/M-Tools können keine Verzeichnisse verarbeiten – alle benötigten Dateien werden vor dem Build ins `build/`-Arbeitsverzeichnis kopiert.

## Lizenz

Die CPA-Workbench (alle eigenen Skripte, Buildsysteme und Dokumente in diesem Repository) steht unter der **MIT-Lizenz**. Siehe Datei [LICENSE](./LICENSE).

**Wichtige Hinweise:**

- Die MIT-Lizenz gilt **ausschließlich** für die eigenen Dateien der CPA-Workbench (Skripte, Buildsystem, Dokumentation).
- Das Betriebssystem **CP/A** sowie alle mitgelieferten Originaldateien aus CP/A (einschließlich `cpa_doc.txt`) unterliegen anderen Lizenzen und sind von der MIT-Lizenz ausgenommen.
- Die externen Tools im Ordner `tools/` (Greaseweazle, k1520DiskTool, cpmtools, m80, linkmt) stehen jeweils unter eigenen Lizenzen.

---

## Bug-Reports und Erweiterungswünsche

Für Fehler, Verbesserungsvorschläge oder neue Funktionen nutze bitte das [GitHub-Ticketsystem (Issues)](https://github.com/olliy78/CPA_Workbench/issues).

- **Fehlerberichte:** Vorlage „Fehlerbericht"
- **Erweiterungswünsche:** Vorlage „Erweiterungswunsch"
- **Fragen:** Auch allgemeine Fragen können als Issue eingestellt werden

Bitte prüfe vor dem Erstellen eines neuen Tickets, ob das Thema bereits gemeldet wurde.

Für allgemeine Fragen und Diskussionen steht auch das Forum von [robotrontechnik.de](https://www.robotrontechnik.de) zur Verfügung.
