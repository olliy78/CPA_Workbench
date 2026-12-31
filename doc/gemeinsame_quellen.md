# Gemeinsame CP/A-Quellen für alle Rechner

Ziel: ein Quellbaum für A5120/A5130/K8924, PC 1715, K8915 (mehrere Generationen), PRG 710 und PRG 710-1. Er übernimmt aus den
vorhandenen Ständen jeweils die beste Fassung. Grundlage ist `bc_a5120` (25.09.1989), der neueste Stand mit den meisten Funktionen.
Die Varianten `bc_a5120`, `bc_a5120_920615`, `gide_a5120` und `pc_1715` bleiben als historische Stände unverändert.

## Aufbau

| Ort | Inhalt |
|---|---|
| `src/_cpa/kern/` | Hauptmodul `bios.mac`, Kaltstart, Nukleus, Monitor, Speicher, Zeitgeber |
| `src/_cpa/floppy/`, `festplatte/`, `bildschirm/`, `tastatur/`, `ramfloppy/`, `geraete/` | Treiber, nach Hardware geordnet |
| `src/_cpa/format/` | `FORMAT.COM`, siehe unten |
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

1. **A5120 aufteilen** – erledigt. Der Stand `4ae2f1d` ergibt in 71 Konfigurationen dieselbe `@os.com` wie `bc_a5120`.
2. **Fehler im Kern beheben** – erledigt bis auf die unten genannten Reste.
3. **PC 1715** – erledigt als `cpa_pc1715`. Maßstab sind die Tests im Emulator, nicht die Bytegleichheit.
4. **K8915**, V3 und Generation 2 – erledigt als `cpa_k8915`; dieselbe Diskette läuft auf beiden.
5. **PRG 710-1** und **PRG 710** – erledigt als `cpa_prg710`; das Gerät wird im Systemmenü gewählt.
6. **GIDE**, Uhrenbaustein und Farbbildschirm als zuschaltbare Zusätze für den A5120 – erledigt (vor Punkt 4 und 5 gezogen).

## Was aus welchem Stand kommt

| Teil | Quelle | Bemerkung |
|---|---|---|
| Kern, Druckertreiber, RAM-Floppys, `dskt` | `bc_a5120` | `dskt` enthält die Zweige für den PC 1715 schon |
| Floppy im DMA-Betrieb mit zweiter CPU (`dskp`, `dskc`) | `bc_a5120` | nur K2526 mit K5120/K5122 |
| Floppy ohne zweite CPU (`/WAIT`) | `pc_1715`, `biopdskp.mac`, `biopdskc.mac` | jetzt `src/_cpa/floppy/bioswtp.mac`, `bioswtc.mac`, für PC 1715, K8915 und PRG 710; die K5122 gibt es mit beiden Polaritäten des Signals MKE, der Kaltstart erkennt sie am Ruhepegel |
| Bildschirm und Tastatur PC 1715 (`crt`, `crtc`, `kbd`, `kbdc`) | `pc_1715` | eigene Dateien in `src/cpa_pc1715`, zu verschieden für Zweige |
| Statuszeile, Uhr, Bildschirmwechsel, Lampen | `bc_a5120` | die Zweige `cpu eq c1715` waren im Kern schon vorhanden |
| GIDE (`gide`, `gipb`), Farbe (`bw2`, `bw2c`), RTC 72421 | `gide_a5120` | Schalter `anzgide`, `rtcgun`, `crt=bwshp`; Unterschiede siehe unten |
| Tastatur K7672.03 (`kbdotp=4`) | `bc_a5120_920615` | arbeitet wie die K7637, meldet aber keine Kennung |

## Rechner

Angaben zu K8915 und PRG aus den Entwürfen 16, 20 und 24 des Emulators.

| Rechner | CPU, Speicher | Floppy | Bildschirm | Tastatur |
|---|---|---|---|---|
| A5120, A5130, K8924 | K2526, 64 K | K5120/K5122 mit zweiter CPU | K7024, F800H | je nach Gerät, automatisch erkannt |
| PC 1715 | eine CPU | `/WAIT` | eigener, im RAM | seriell |
| K8915 V3 | 045-8762, 128 K, Umschaltung A8H | K5122 `/WAIT` | K7024, 1000H | K7672 seriell, 52H/53H (`bioskbx.mac`) |
| K8915 Generation 2 | K2521 und K3528, Umschaltung A8H | wie V3 | wie V3 | wie V3 |
| K8915 Generation 1 | vermutlich wie Generation 2 | wie V3 | wie V3 | K7634 parallel über K7028 |
| PRG 710-1 | K2521, 64 K, Umschaltung E8H–EBH | K5122 `/WAIT` | K7024, F800H | K7672.03 seriell, 5EH/5FH |
| PRG 710 | wie PRG 710-1 | wie PRG 710-1 | wie PRG 710-1 | Tastaturcontroller an C8H/C9H |

Folgen für den Entwurf:

- **K8915:** Im Betrieb ist überall RAM (A8H = 8FH), der Bildspeicher ist nur bei ausgeblendetem unteren RAM sichtbar (06H). `crton`
  und `crtoff` schalten also um. Solange der Schirm eingeblendet ist, fehlen 0000H–3FFFH: kein Stack und keine Nutzerdaten dort.
  V3 und Generation 2 verhalten sich dabei gleich, ein gemeinsames `setup.mac` reicht.
- **PRG:** siehe Abschnitt PRG 710 und 710-1.
- **K8915 Generation 1** kennt der Emulator nicht (kein EPROM-Abzug), sie bliebe ungetestet.

### Durchgesehen und nicht übernommen

| Quelle | Grund |
|---|---|
| `bc_a5120_920615`, übriges BIOS | Zweig von 1987; die im Kopf der `BIOP.MAC` genannten Neuerungen enthält der Stand von 1989 schon |
| `bc_a5120_920615`, RAM-Floppy KES | unvollständig, die Umschaltung des Speichers fehlt auch dort |
| `bc_a5120_920615`, `BIOS1` bis `BIOSXON` | dieselbe Hauptquelle mit anderen Einstellungen |
| `pc_1715/druckpio.mac` | ältere Fassung des PIO-Treibers 1152, als `bioscpio.mac` vorhanden |
| `pc_1715/k6311.mac` | K6311 mit festen Adressen 44H bis 47H und fest eingebautem Zeilenvorschub nach 0CH; nirgends eingebunden |
| `cpakey.mac` | Anwenderprogramm, kein Teil des Systems |

## GIDE und Farbkarte: Unterschiede zu `gide_a5120`

- Die Zusätze sind einzeln wählbar und ab Werk aus. Alle übrigen Optionen des A5120 bleiben nutzbar.
- Die Platte beginnt mit C: oder nach dem letzten Diskettenlaufwerk. Die Laufwerkstabelle entsteht aus `diskA` bis `diskD`.
- Beim Warmstart wird nur nachgesehen, ob es das Laufwerk gibt. Das Original wählt es dafür an und greift auf die Diskette zu.
- Fehlt die Platte, startet das System von A:. Die Startmeldung zeigt dann „nicht gefunden“, beim Uhrenbaustein „??“.
- Wartet der Uhrenbaustein zu lange, bleibt die alte Anzeige stehen. Das Original wartet endlos.
- Die Workbench baut nicht, wenn die GIDE-Karte Adressen einer anderen gewählten Karte belegt (ab Werk etwa NANOS ab der dritten Karte).
- Werkzeuge (`additions/gide_a5120`) kommen auf die Diskette, sobald ein Zusatz gewählt ist, `k2526ul4.bin` nur mit GIDE-Laufwerken.
- Der Farbtreiber ist unverändert übernommen. Beim Einfügen und Löschen von Zeilen wandern die Farben nicht mit.

Geprüft ist im Emulator: Lesen und Schreiben auf der Platte, Start von der Platte mit UL4, Betrieb ohne Karte. Mit der Farbkarte
startet das System und zeigt lesbaren Text; die Farben selbst prüft kein Test.
Die K7672.03 ist nur übersetzt.

## PC 1715: Unterschiede zu `pc_1715`

- Kern vom 25.09.1989 statt 24.05.1988, dazu CCP von 1989 und BDOS von 1988; CPABAS und Bootkopf sind die des PC 1715.
- Neu: Uhr auch mit Sekunden und Datum, Warmstart durch Neustart, Monitor ohne STOP-Funktion, alle Druckertreiber.
- IBM-Disketten werden immer erkannt, der Schalter `ibmfrm` entfällt.
- CTC-Kanal 2 merkt sich das Bildschirmformat über einen Neustart. Der große Bildschirm schreibt jetzt 80H statt 0 (Programme
  prüfen nur Bit 6). Eine gelesene 0 heißt: Der Merker ist beim Rücksetzen verloren gegangen, dann gilt das eingestellte Format.
- STOP und Monitor-Taste leeren den Tastaturpuffer sofort, wie am A5120.

## K8915

- **Diskette:** 80 Zylinder, 2 Seiten, 5 × 1024 Bytes, zwei Systemspuren, 780 KByte. Sektor 1 beginnt mit einem Kopf von 16 Byte
  (Ladeadresse, Einsprung, Sektoren je Zylinder, CRC). Das Lade-ROM ist in diesem Teil bei beiden Generationen gleich.
- **Laden:** Das ROM lädt nach 6000H, ein Umlader bringt `@os.com` nach 0100H, der Vorlader (`src/cpa_k8915/lader`) setzt die
  Schnittstellen zurück und legt CCP, BDOS und BIOS an ihren Platz. Die Bytes 20H und 21H des ersten Sektors bleiben 0: Daran
  erkennt CP/A, dass vorn Systemspuren liegen und kein Verzeichnis.
- **Neustart** über das Lade-ROM (0462H), ohne Rückfrage.
- **Uhrtakt** 25 ms wie am PC 1715 (`tim1sw`), weil die CTC-Kanäle 2 und 3 nicht verbunden sind.
- **Tastatur K7672:** BREAK = STOP, CLEAR = Bildschirm drucken, ALT1 = Monitor, CAPS mit Lampe. RESET liefert 03H.
- **Schnittstellen:** V.24 40H (Takt 48H), Drucker 42H (4AH), DFÜ 50H (58H). Die Kopplung geht nicht über DFÜ, dieselbe SIO bedient
  die Tastatur.
- **Nicht dabei:** Umlaute, Statuszeile, OSS, EM256, MKD256, NANOS, Festplatte.

Geprüft ist alles nur im Emulator, nicht an einem K8915.

## PRG 710 und 710-1

- **Gemeinsame Variante:** Für CP/A unterscheiden sich beide nur in der Tastatur (`tast` in `setup.mac`). Mit der falschen Einstellung
  startet das System, nimmt aber keine Eingabe an.
- **Diskette:** Format wie am K8915, zwei Systemspuren. Das Lade-ROM holt 512 Byte nach 0400H und prüft die Kennung `SYL`. Der
  Bootsektor (`tools/cpa_builder.py`) liest dann mit dem Unterprogramm 03FDH des ROMs beide Systemspuren nach 6000H.
- **Bildschirm:** K7024 auf F800H bis FFFFH, eingeblendet über Port E8H (Seite F = FFH), sonst RAM. F000H bis F7FFH bleibt immer RAM. Der
  Bildpuffer kostet dadurch keinen Programmspeicher. Alle Treiber, die auf den Schirm zugreifen, müssen unter F800H liegen; das
  prüft `bios.mac` beim Übersetzen.
- **Neustart** ohne Tastendruck: Das BIOS kopiert das Lade-ROM wie dieses selbst in den RAM und benutzt dessen Unterprogramme. Ist
  keine Systemdiskette da, startet das ROM von vorn und wartet auf ENTER (PRG 710: ET).
- **Kein RESET-Taster:** Die Geräte werden zum Rücksetzen aus- und eingeschaltet, die Tastatur beginnt dann ebenfalls neu. Nur wenn das
  BIOS selbst in das Lade-ROM zurückkehrt, muss es die K7672.03 vorher aus dem DCP-Betrieb holen, sonst erkennt das ROM ENTER nicht.
- **Tastatur K7672.03** (710-1): Treiber des K8915. **K7609** (710): Tastaturcontroller 8279, eigener Teil im selben Treiber
  `bioskbx.mac`. Code 10H = STOP, mit Umschalttaste Monitor, 18H = Bildschirm drucken, 28H = Strg für die nächste Taste, mit
  Umschalttaste CASE (groß/klein vertauscht). Welche der unbeschrifteten Kappen diese Codes liefert, ist nicht gesichert. Tasten
  wiederholen sich nicht.
- **Schnittstellen:** ZIFSS 5CH (Takt 58H), V.24 50H (5AH), Hauptdrucker 5EH (58H) nur am 710. Am 710-1 hängt an 5EH die Tastatur, sie
  braucht den Takt 58H für 9600 Baud. Die Workbench prüft das.
- **Nicht dabei:** wie am K8915, dazu EPROMmer, Fernschreiber und Lochband.

Geprüft ist alles nur im Emulator, nicht an einem PRG.

## FORMAT.COM

Eigenes Formatierprogramm, ein Quelltext für alle Rechner. Der Builder baut es mit dem System und legt es auf jede Diskette.

- **Dialog:** Laufwerk, Laufwerkstyp, Startdiskette ja oder nein, System, Format. ENTER nimmt jeweils den Vorschlag, ^C bricht ab.
- **Laufwerkstyp** kommt aus dem BIOS. Stimmt er nicht, gibt der Anwender mit `A` einen anderen vor. Gemessen oder probiert wird
  nichts. Mit vorgegebenem Typ wartet FORMAT 13 ms je Schritt, sonst die Zeit aus dem BIOS.
- **Formate:** 5 × 1024, 16 × 256, 26 × 128 und 9 × 512 (MS-DOS, mit leerer FAT) für 40 und 80 Spuren, ein- und doppelseitig. `W`
  schreibt 40-Spur-Disketten im 80-Spur-Laufwerk mit doppelten Schritten. Neue Formate kommen in die Tabelle in `fmttab.mac`.
- **Startdiskette:** Bootsektor, Verzeichnis und `@OS.COM` entstehen beim Formatieren. Zur Wahl stehen alle `@OS*.COM` und `OS*.COM` des
  aktuellen Laufwerks für diesen Rechner, vorgeschlagen wird das laufende System. Es wird an einer Kennung aus Rechner und Prüfsumme
  der Quellen erkannt, die der Builder ins BIOS schreibt (`bioskenn.mac`). Das ausgewählte System muss das Laufwerk kennen, von
  dem es starten soll.
- **Startfähig:** A5120 780K, 390K (einseitig, 80 Spuren) und 190K (einseitig, 40 Spuren); PC 1715 800K; K8915 und PRG 780K.
- **Prüfen:** Jede Spur wird Byte für Byte zurückgelesen. Nach drei Fehlversuchen fragt FORMAT, ob es weitergehen soll.
- **Fehlt noch:** 8-Zoll-Laufwerke (werden abgewiesen), Kopieren, eigene Formate. Am A5120 gibt es dafür weiterhin `FORMATB.COM`.

Am A5120 liest das Lade-ROM nur Kopf 0. Das Startsystem steht deshalb auf Spur 0 und auf Kopf 0 des zweiten Zylinders; ab Stelle 343H
dieser Spur beschreiben 25 Byte das Laufwerk, von dem es `@OS.COM` liest.

Geprüft ist alles nur im Emulator. Er setzt am A5120 geschriebene Spuren neu zusammen, die Lücken prüft er dort also nicht.

## Korrekturen gegenüber `bc_a5120`

| Stelle | Fehler | Korrektur |
|---|---|---|
| `biosnuc.mac`, Neustart | Das System hing nach `wbootv=1`, ebenso bei `wbootv=3` ohne RAM-Floppy: Der Index-Interrupt der Floppy traf bei laufendem Motor das Lade-ROM | Interrupts von Floppy, PIO-Drucker und Kopplung vorher sperren |
| `biosnuc.mac` | Monitor ohne STOP-Funktion übersetzte nicht (`stpstk` fehlte) | Routine nur noch mit STOP-Funktion; sonst ruft sie niemand |
| `bioscdrv.mac` | Tippfehler `cdtcd1`; Typ 2 wurde nur für Drucker 1 erkannt | berichtigt |
| `bioscsib.mac` | Treiber für Strombauch wartete endlos (`jr` statt `jr z`) | berichtigt |
| `biosch54.mac` | Tippfehler `ltspst` | berichtigt |
| `biosnuc.mac`, Längenprüfung | Reicht das BIOS über 0FFFFH hinaus, galt es als kurz genug (nur ohne Bildschirmpuffer über dem BIOS, also am K8915) | Längen statt Adressen vergleichen |
| `bioswtc.mac` | Das Lade-ROM des PRG lässt das Marken-Flipflop der K5122 gesetzt; der Kaltstart maß dann die falsche Polarität (Lesefehler) | Flipflop vor der Messung zurücksetzen |
| `biosdskt.mac`, `/WAIT`-Betrieb | „Bad Sector“: Eine Umdrehung dauert genau acht 25-ms-Takte. Traf der Uhrinterrupt eine Sektorkennung, dann bei jeder Umdrehung wieder (PC 1715 und K8915) | nach 60 Fehlversuchen den Takt gegen die Drehung verschieben |
| PIO-Druckertreiber | gleiche Marken, nur ein Treiber je BIOS | eigene Marken je Treiber: `cd5…`, `cd6…`, `cd7…`, `cd9…`, `cdh54…` |

Am A5120 sind im Emulator auch NANOS (1 bis 4 Karten), OSS, MKD256, EM256, RAF, K5120 und DSY5 mit gesteckter Karte geprüft; auf M:
wird dabei geschrieben und gelesen. OSS verträgt sich nicht mit dem Warmstart durch Neustart: Der Treiber löscht sie bei jedem Kaltstart.

Die Druckertreiber sind übersetzt und das System startet damit; an einem Drucker geprüft sind sie nicht.

## Bekannte Reste

| Stelle | Fehler |
|---|---|
| Druckertreiber 7 und 8 | nicht gemeinsam: gleicher Treiber, umgekehrte Signale |
| Warmstart | `wbootv=4` braucht `@CCP.COM`, die Datei gibt es nicht; nicht im Systemmenü |
| Diskettenpuffer | `dbufsz=7` startet nicht; nicht im Systemmenü |
| Speicher | 32 K startet nicht, bleibt gesperrt |
| nur PC 1715 | Umlaute und OSS-Karte nicht unterstützt: im Bildschirmtreiber fehlt die Umkodierung, zur Karte am PC 1715 fehlen Angaben |
