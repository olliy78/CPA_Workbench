# Rekonstruktion der nur binär vorliegenden CP/A-Teile

Stand 2026-12-30. Prüfen: `python3 tools/rekonstruktion/pruefen.py` (baut alles mit M80 auf `cparun`).

| Quelle | ergibt `prebuilt/…` | Stempel im Modul | Ergebnis |
|---|---|---|---|
| `src/ccp89.mac` | `bc_a5120`, `gide_a5120` `ccp.erl` | 11.01.89 | Datei bitgleich |
| `src/ccp87.mac` | `pc_1715`, `bc_a5120_920615` `ccp.erl` | 06.03.87 | Inhalt gleich ¹ |
| `src/bdos88.mac` | `bc_a5120`, `gide_a5120` `bdos.erl` | 11.09.88 | Datei bitgleich |
| `src/bdos86.mac` | `pc_1715`, `bc_a5120_920615` `bdos.erl` | 24.08.86 | Inhalt gleich ¹ |
| `src/cpbas51.mac` | `bc_a5120`, `bc_a5120_920615` `cpabas.erl` | – | Datei bitgleich |
| `src/cpbas17.mac` | `pc_1715` `cpabas.erl` | – | Datei bitgleich |

¹ Hinter dem Dateiendesatz steht im letzten 128-Byte-Satz zufälliger Pufferinhalt von M80.

Der Builder assembliert diese Quellen bei jedem Bau von `@os.com` (`MODULE_SOURCES` in `tools/cpa_builder.py`; GIDE nimmt für
CPABAS `src/gide_a5120/cpabas.mac`). Die `.erl` in `prebuilt/` sind nur noch Referenz für `pruefen.py` und Ersatz für Varianten
ohne Eintrag. Nach einer gewollten Änderung an den Quellen meldet `pruefen.py` erwartungsgemäß `VERSCHIEDEN`.

## Werkzeuge

- **CP/A** wurde mit **M80** übersetzt und mit LINKMT gebunden: Mit M80 3.50 (`tools/m80.com`) entstehen die Module bitgleich,
  einschließlich der Verkettung externer Bezüge.
- **DRI-Werkzeuge auf `cparun`** (Quellen `OS2CCP.ASM`, `OS3BDOS.ASM`): MAC 2.0 übersetzt beide fehlerfrei. RMAC 1.1 meldet beim
  BDOS einen E-Fehler in der Zeile `bios equ ($ and 0ff00h)+100h`. ASM 2.0 kennt kein `ELSE` und ist deshalb für diese Quellen
  ungeeignet. LOAD und LINK sind nicht erprobt.

## Herkunft

Vorlage ist **CP/M 2.2** (DRI, Quelltext Februar 1980): Funktion 12 meldet 22H, die Funktionen 37 und 40 sind vorhanden.
Verglichen wurde die Befehlsfolge gegen die mit MAC gebaute DRI-Quelle (Sprung-/Datenadressen ausgeklammert, Treffer ab
drei aufeinanderfolgenden Befehlen, `JP`→`JR` zählt als übernommen). Zufallstreffer des Verfahrens: 4–6 %.

| Modul | Befehle | aus CP/M 2.2 | davon nur `JP`→`JR` | CP/A-eigen |
|---|---|---|---|---|
| BDOS PC 1715 (1986) | 1759 | 1672 (95 %) | 132 | 87 |
| BDOS A5120 (1988) | 1779 | 1612 (91 %) | 125 | 167 |
| CCP PC 1715 (1987) | 846 | 294 (35 %) | 48 | 552 |
| CCP A5120 (1989) | 834 | 241 (29 %) | 44 | 593 |

Beim CCP ist die Zahl eine Untergrenze: Aufbau und Abläufe sind die von DRI, der Code ist aber durchgehend auf Z80 und
kürzere Unterprogramme umgeschrieben. CPABAS und das BIOS haben in CP/M kein Gegenstück als Quelle dieser Rechner.

### Eigenes im BDOS
- kein `^S`, keine Tastaturpufferung (`KBCHAR` entfällt); `^S` und DEL wirken wie `^H`
- hängende Laufwerksumschaltung (`OLDDSK`), Disk-Reset wählt das Kaltstartlaufwerk (`DISKO`)
- IX/IY werden gerettet; Stapel 32 statt 24 Ebenen
- Kopierschutz in `RENAME`: Beim Umbenennen einer Datei `*.$$$` in einen Namen mit gesetztem Bit 7 im letzten Typzeichen
  wird mit „File R/O“ abgebrochen und das Verzeichnis nicht wie verlangt geändert
- nur A5120 (1988): Satznummern über 16 Bit in `SEEK`/`ATRAN` (Laufwerke über 8 MB); Schreiben auf eine R/O gesetzte
  Diskette meldet sie neu an (`RELOG`), statt mit „R/O“ abzubrechen

### Eigenes im CCP
- Kommandos `CLK`, `EXT`, `RES`, `SWAP`, `GO` und die nachladbare Kommandotabelle
- Nutzernummer im Bereitschaftszeichen, Kommandosuche auch unter USER 0 und auf dem Kaltstartlaufwerk

## Vorlagen
- Reassemblate `bdos_cpa.asm`, `bdos_cpa2.asm`, `ccp_cpa.asm`, `ccp_cpa2.asm` von V. Pohlers (2011/2014, AS-Assembler)
- DRI-Quellen CP/M 2.2; Kommentare und Namen stammen großenteils von dort
- `src/gide_a5120/cpabas.mac`

Diese Quellen fallen nicht unter die MIT-Lizenz der Workbench.
