# Gemeinsame CP/A-Quellen für alle Rechner

Ziel: ein Quellbaum für A5120/A5130/K8924, PC 1715, K8915 (mehrere Generationen), PRG 710 und PRG 710-1. Er übernimmt aus den
vorhandenen Ständen jeweils die beste Fassung. Grundlage ist `bc_a5120` (25.09.1989), der neueste Stand mit den meisten Funktionen.
Die Varianten `bc_a5120`, `bc_a5120_920615`, `gide_a5120` und `pc_1715` bleiben als historische Stände unverändert.

## Aufbau

| Ort | Inhalt |
|---|---|
| `src/_cpa/kern/` | Hauptmodul `bios.mac`, Kaltstart, Nukleus, Monitor, Speicher, Zeitgeber |
| `src/_cpa/floppy/`, `bildschirm/`, `tastatur/`, `ramfloppy/`, `geraete/` | Treiber, nach Hardware geordnet |
| `src/cpa_<rechner>/setup.mac` | alles, was den Rechner ausmacht: Karten, Adressen, Laufwerke, Funktionen, Makros `crton`/`crtoff` |
| `config/cpa_<rechner>/Kconfig.system` | Systemmenü; schreibt nur in `setup.mac` |

Regeln:

- Der Builder kopiert erst alle Ordner aus `src/_cpa`, danach den Ordner des Rechners flach nach `build/`. Eine gleichnamige Datei im
  Rechnerordner ersetzt also die gemeinsame. Zwei gleiche Namen innerhalb von `src/_cpa` brechen den Bau ab.
- M80 erlaubt kein `include` in einer `include`-Datei. Deshalb bindet nur `bios.mac` Dateien ein.
- Dateinamen höchstens 8+3 Zeichen, Zeilenende CRLF.
- Unterscheidet sich Hardware nur in Adressen oder einzelnen Befehlen: Wert oder Makro in `setup.mac`. Unterscheidet sie sich im
  Ablauf: eigene Treiberdatei. Keine Abfrage des Rechners mitten im Treiber; abgefragt wird die Karte (`fdc`, `crt`, `cpu`).
- Jede Änderung an `src/_cpa` wird mit allen Rechnern getestet.

## Reihenfolge

1. **A5120 aufteilen** – erledigt. `cpa_a5120` ergibt dieselbe `@os.com` wie `bc_a5120`; das prüft
   `test_gemeinsame_quellen_ergeben_noch_bc_a5120`. Mit der ersten Korrektur am Kern fällt dieser Test weg.
2. **Fehler im Kern beheben** (Liste unten), danach die zugehörigen Sperren in der `Kconfig.system` entfernen.
3. **PC 1715** – fehlende Treiber aus `pc_1715`. Maßstab sind die Tests im Emulator, nicht die Bytegleichheit.
4. **K8915**, zuerst V3, dann Generation 2.
5. **PRG 710-1**, dann **PRG 710**.
6. **GIDE** und Farbbildschirm als zuschaltbare Zusätze für den A5120.

## Was aus welchem Stand kommt

| Teil | Quelle | Bemerkung |
|---|---|---|
| Kern, Druckertreiber, RAM-Floppys, `dskt` | `bc_a5120` | `dskt` enthält die Zweige für den PC 1715 schon |
| Floppy im DMA-Betrieb mit zweiter CPU (`dskp`, `dskc`) | `bc_a5120` | nur K2526 mit K5120/K5122 |
| Floppy ohne zweite CPU (`/WAIT`) | `pc_1715`, `biopdskp.mac` | Vorlage auch für K8915 und PRG; laut Kopf der Datei auf der AMF-Karte bis auf das umgekehrte Signal MKE gleich |
| Bildschirm und Tastatur PC 1715 (`crt`, `crtc`, `kbd`, `kbdc`) | `pc_1715` | eigene Dateien, zu verschieden für Zweige |
| Statuszeile, Uhr, Bildschirmwechsel, Lampen | `pc_1715` | einzeln in `tim`, `nuc`, `cld3` einarbeiten |
| GIDE (`gide`, `gipb`), Farbe (`bw2`, `bw2c`), RTC 72421 | `gide_a5120` | die Änderungen an `nuc`, `tim`, `cld3`, `chk` sind klein und stehen schon in `if` |
| Stand 15.06.1992 | `bc_a5120_920615` | älterer Zweig von 1987; noch nicht im Einzelnen auf übernehmenswerte Teile durchgesehen |

## Rechner

Angaben zu K8915 und PRG aus den Entwürfen 16, 20 und 24 des Emulators.

| Rechner | CPU, Speicher | Floppy | Bildschirm | Tastatur |
|---|---|---|---|---|
| A5120, A5130, K8924 | K2526, 64 K | K5120/K5122 mit zweiter CPU | K7024, F800H | je nach Gerät, automatisch erkannt |
| PC 1715 | eine CPU | `/WAIT` | eigener, im RAM | seriell |
| K8915 V3 | 045-8762, 128 K, Umschaltung A8H | K5122 `/WAIT` | K7024, 1000H | K7672 seriell, 52H/53H |
| K8915 Generation 2 | K2521 und K3528, Umschaltung A8H | wie V3 | wie V3 | wie V3 |
| K8915 Generation 1 | vermutlich wie Generation 2 | wie V3 | wie V3 | K7634 parallel über K7028 |
| PRG 710-1 | K2521, 64 K, Umschaltung E8H–EBH | K5122 `/WAIT` | K7024, F800H | K7672.03 seriell, 5EH/5FH |
| PRG 710 | wie PRG 710-1 | wie PRG 710-1 | wie PRG 710-1 | Tastaturcontroller an C8H/C9H |

Folgen für den Entwurf:

- **K8915:** Im Betrieb ist überall RAM (A8H = 87H), der Bildspeicher ist nur bei ausgeblendetem unteren RAM sichtbar (06H). `crton`
  und `crtoff` schalten also um. Solange der Schirm eingeblendet ist, fehlen 0000H–3FFFH: kein Stack und keine Nutzerdaten dort.
  V3 und Generation 2 verhalten sich dabei gleich, ein gemeinsames `setup.mac` dürfte reichen.
- **PRG:** Umgeschaltet wird in Seiten zu 4 K. Mit dem Bildschirm verschwindet voraussichtlich die ganze RAM-Seite F000H–FFFFH; BIOS-Code, Stack und
  Interruptvektoren müssten dann unter F000H liegen. Vor Beginn im Emulator prüfen.
- **K8915 Generation 1** kennt der Emulator nicht (kein EPROM-Abzug), sie bliebe ungetestet.
- **Systemdiskette:** Bootsektor und Ladeweg von K8915 und PRG sind noch zu klären, der Builder kennt nur A5120 und PC 1715.

## Bekannte Fehler in den übernommenen Quellen

| Stelle | Fehler |
|---|---|
| `biosnuc.mac` | Monitor ohne STOP-Funktion: `stpstk` fehlt |
| `bioscdrv.mac` | Tippfehler `cdtcd1` |
| `bioscsib.mac` | Treiber für Strombauch übersetzt nicht |
| `biosch54.mac` | `ltspst` nicht vereinbart |
| `bioscpio.mac`, `bioscp54.mac`, `bioscp56.mac` | gleiche Marken, nur ein PIO-Treiber je BIOS |
| Warmstart | `wbootv=1` hängt, `wbootv=4` ist mit `dbufsz=7` untauglich |
| Speicher | 32 K startet nicht |
| Disketten | mit `format=0` ist die Startdiskette nicht lesbar |
| nur PC 1715 | Umlaute (`umlumc` fehlt), OSS-Treiber fehlen, PIO-Drucker 5 und 6 |
