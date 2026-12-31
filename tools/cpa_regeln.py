#!/usr/bin/env python3
# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""
Prüft eine Systemkonfiguration, bevor sie in die Quellen geschrieben und gebaut wird.

Nicht jede Einstellung, die CP/A vorsieht, funktioniert mit den vorliegenden Quellen: bei
manchen bricht M80 ab, bei anderen entsteht ohne Fehlermeldung ein System, das nicht startet.
Was geht, steht als Zusatz zu Kconfig in der Kconfig.system der Variante, je Option vor 'help':

    gesperrt "Grund"            Option geht nicht; die Oberfläche bietet sie nicht an
    braucht NAME "Grund"        nur zusammen mit NAME
    ohne_braucht NAME "Grund"   ist die Option aus, muss NAME an sein
    nicht_mit NAME "Grund"      nicht zusammen mit NAME
    pruefe ART                  Schreibweise eines Textfeldes, ART siehe PRUEFER

Wer einen Fehler in den Quellen behebt, nimmt die zugehörige Zeile dort heraus.
"""

import re

from cpa_kconfig_parser import KconfigChoice, KconfigConfig, KconfigMenu

PREFIX = 'CONFIG_'

#: PIO-Druckertreiber → Quelldatei.  In den historischen Quellen benutzen alle dieselben Marken
#: (cdpini, cdpsr1, loutw3 …), deshalb passt dort nur eine Datei in ein BIOS.  Typ 7 und 8 sind
#: derselbe Treiber.
PIO_TREIBER = {'5': 'BIOSCPIO', '6': 'BIOSCP54', '7': 'BIOSCP56', '8': 'BIOSCP56'}

#: Das Feld in bios.mac fasst 126 Zeichen, M80 verwirft aber den Rest überlanger Zeilen
#: samt schließendem Apostroph (gemessen: 116 geht, 119 nicht).
AUTOSTART_LAENGE = 116


def optionen(kconfig):
    """Alle config-Einträge, auch die in Menüs und Auswahlen."""
    for e in getattr(kconfig, 'children', []) or getattr(kconfig, 'configs', []):
        if isinstance(e, KconfigConfig):
            yield e
        elif isinstance(e, (KconfigMenu, KconfigChoice)):
            yield from optionen(e)


# ── Schreibweise der Textfelder ─────────────────────────────────────────────

def _port(wert):
    if wert in ('', '0'):
        return ''
    if re.fullmatch(r'0*[0-9a-fA-F]{1,2}h', wert) and wert[0].isdigit():
        return ''
    ziffern = re.fullmatch(r'0*([0-9a-fA-F]{1,2})h?', wert)
    if not ziffern:
        return f'„{wert}“ ist keine Portadresse (0h bis 0ffh)'
    vorschlag = ziffern.group(1)
    if not vorschlag[0].isdigit():
        vorschlag = '0' + vorschlag
    # Ohne h läse M80 die Zahl dezimal: 50 baut, spricht aber Port 32h an.
    return f'„{wert}“ muss hexadezimal als „{vorschlag}h“ geschrieben werden'


def _port_uc1_k8915(wert):
    if _port(wert):
        return _port(wert)
    # Der Koppeltreiber stellt Interruptvektor und Betriebsart der ganzen SIO ein (bioschdc.mac).
    if 0x50 <= int(wert.rstrip('hH') or '0', 16) <= 0x57:
        return f'„{wert}“ geht nicht: dieselbe SIO bedient die Tastatur'
    return ''


def _nanos(wert):
    if not wert.strip('0'):
        return 'Adresse fehlt'
    # Der Treiber setzt die unteren drei Bits selbst (biosrna.mac).
    return _port(wert) or ('' if wert[-2] in '08' else
                           f'„{wert}“: die letzte Ziffer muss 0 oder 8 sein')


def _byte(wert):
    m = re.fullmatch(r'(\d+)|(\d[0-9a-fA-F]*)h', wert or '0')
    zahl = None if not m else int(m.group(1)) if m.group(1) else int(m.group(2), 16)
    return '' if zahl is not None and zahl <= 255 else f'„{wert}“ ist keine Zahl von 0 bis 255'


def _autostart(wert):
    if len(wert) > AUTOSTART_LAENGE:
        return f'höchstens {AUTOSTART_LAENGE} Zeichen (es sind {len(wert)})'
    if not wert.isascii() or not wert.isprintable() or re.search(r'[\'"\\]', wert):
        return 'keine Umlaute, Anführungszeichen, Apostrophe und Rückstriche'
    if wert != wert.upper():
        # Der CCP wandelt nur Getipptes um; den Autostart sucht er so, wie er dasteht.
        return f'nur Großbuchstaben: „{wert.upper()}“'
    return ''


def _statuszeile(wert):
    if len(wert) > 17:
        # In diesem Feld erscheinen auch die BIOS-Meldungen, und die sind 17 Zeichen lang.
        return f'höchstens 17 Zeichen (es sind {len(wert)})'
    if not wert.isascii() or not wert.isprintable() or re.search(r'[\'"\\]', wert):
        return 'keine Umlaute, Anführungszeichen, Apostrophe und Rückstriche'
    return ''


def treiber(wert):
    """Treiber-Typ aus PSCBT; '' ohne Gerät (0)."""
    return '' if not (wert or '').strip('0') else wert[-1]


def _schnittstelle(wert, uc1=False, typen='013', pio='5678'):
    if not wert.strip('0'):
        # 00000 = kein Gerät, wie 0.  DC1/DC3 ohne Übertragungsformat gibt es nicht.
        return ''
    if pio and re.fullmatch(rf'0000[{pio}]', wert):
        return 'die Koppelschnittstelle kann keinen PIO-Drucker bedienen' if uc1 else ''
    if re.fullmatch(rf'[0-2][1-3][5-8][1-9][{typen}]', wert):
        return ''
    moeglich = typen if uc1 else typen + pio
    if re.fullmatch(rf'\d{{4}}[^{typen}{pio}]', wert):
        return (f'„{wert}“: Treiber-Typ {wert[-1]} funktioniert nicht, möglich sind '
                + ', '.join(moeglich[:-1]) + ' und ' + moeglich[-1])
    return (f'„{wert}“ ist kein Wert der Form PSCBT, z. B. 01811 oder 11710'
            + ('' if uc1 or not pio else '; PIO-Drucker ' + ' oder '.join(f'0000{p}' for p in pio)) + '; 0 = kein Gerät')


PRUEFER = {'port': _port, 'port_uc1_k8915': _port_uc1_k8915, 'statuszeile': _statuszeile, 'nanos': _nanos, 'byte': _byte, 'autostart': _autostart,
           'schnittstelle': _schnittstelle, 'uc1': lambda w: _schnittstelle(w, uc1=True),
           # Die älteren Quellen (bc_a5120_920615) haben nur die Treiber 0, 1 und 5.
           'schnittstelle015': lambda w: _schnittstelle(w, typen='01', pio='5'),
           # pc_1715: die PIO-Treiber 5 und 6 übersetzen nicht.
           'schnittstelle0178': lambda w: _schnittstelle(w, typen='01', pio='78'),
           # Gemeinsame Quellen (src/_cpa): alle Treiber, die PIO-Treiber auch nebeneinander.
           'schnittstelle_alle': lambda w: _schnittstelle(w, typen='0123', pio='56789'),
           # K8915 (54H bis 57H gehören der Tastatur-SIO) und PRG: kein PIO-Drucker.
           'schnittstelle_sio': lambda w: _schnittstelle(w, typen='0123', pio=''),
           'uc101': lambda w: _schnittstelle(w, uc1=True, typen='01', pio='5')}


# ── Zusammenhänge ───────────────────────────────────────────────────────────

def _geraete(opt, wert):
    """Regeln über mehrere Felder der zeichenweisen Geräte (TTY, LPT, UC1)."""
    typen, alle = {}, False
    for name, cfg in opt.items():
        if not cfg.pruefe.startswith(('schnittstelle', 'uc1')):
            continue
        alle |= cfg.pruefe == 'schnittstelle_alle'
        typ, geraet = treiber(wert(name)), name[-3:]        # SYSTEM_SERIAL_IOBTTY → TTY
        if not typ:
            continue
        typen[geraet] = typ
        for teil in ('DAT', 'STA') if typ in '56789' else ('DAT', 'STA', 'CTS', 'CTR'):
            port = f'SYSTEM_SERIAL_{geraet}{teil}'
            if port in opt and not wert(port).strip('0hH'):
                yield f'{opt[port].label}: Adresse fehlt'
    pio = {g: t for g, t in typen.items() if t in PIO_TREIBER}
    if alle:
        # Der Treiber wird für genau eine Polarität übersetzt.
        if {'7', '8'} <= set(pio.values()):
            yield 'PIO-Drucker Typ 7 und Typ 8 gehen nicht zusammen: gleicher Treiber, umgekehrte Signale'
    elif len({PIO_TREIBER[t] for t in pio.values()}) > 1:
        yield ('PIO-Drucker ' + ' und '.join(f'Typ {t} ({g})' for g, t in pio.items())
               + ' gehen nicht zusammen: ihre Treiber benutzen dieselben Marken')


def _nanos_karten(opt, wert):
    """Die benutzten Karten brauchen verschiedene Adressen."""
    if 'SYSTEM_RAMDISK_NANOS' not in opt or wert('SYSTEM_RAMDISK_NANOS') != 'y':
        return
    anzahl = next((i for i in range(1, 5) if wert(f'SYSTEM_NANOS_{i}') == 'y'), 1)
    adressen = [wert(f'SYSTEM_NANOS_ADR{i}').lower().lstrip('0') for i in range(1, anzahl + 1)]
    if len(set(adressen)) < anzahl:
        yield f'NANOS: {anzahl} Karten brauchen {anzahl} verschiedene Adressen'


def _gide_adresse(opt, wert):
    """Die GIDE-Karte belegt 16 Adressen; dort darf keine andere gewählte Karte liegen."""
    if 'SYSTEM_GIDEADR' not in opt or not (
            wert('SYSTEM_RTCGUNX') == 'y'
            or any(wert(f'SYSTEM_ANZGIDE_{n}') == 'y' for n in range(1, 9))):
        return
    feld, text = opt['SYSTEM_GIDEADR'], wert('SYSTEM_GIDEADR')
    if _port(text):
        return                                              # schon beim Feld selbst gemeldet
    basis = int(text.rstrip('hH') or '0', 16)
    if not basis or basis % 16:
        yield f'{feld.label}: „{text}“ geht nicht, die letzte Ziffer muss 0 sein, z. B. 0d0h'
        return
    karten = []                                             # (Name, erste Adresse, Anzahl)
    if wert('SYSTEM_RAMDISK_NANOS') == 'y':
        anzahl = next((i for i in range(1, 5) if wert(f'SYSTEM_NANOS_{i}') == 'y'), 1)
        for i in range(1, anzahl + 1):
            adresse = wert(f'SYSTEM_NANOS_ADR{i}')
            if not _nanos(adresse):
                karten.append((f'NANOS-Karte {i}', int(adresse.rstrip('hH'), 16), 8))
    if wert('SYSTEM_RAMDISK_RAF') == 'y':
        karten.append(('RAF-Karte', 0x88, 8))
    if wert('SYSTEM_RAMDISK_EM256') == 'y':
        karten.append(('EM256-Karte', 0xA8, 8))
    if wert('SYSTEM_CRT_BWSHP') == 'y':
        karten.append(('Farbkarte', 0xF1, 2))
    for name, anfang, laenge in karten:
        if anfang < basis + 16 and basis < anfang + laenge:
            yield f'{feld.label}: „{text}“ belegt schon die {name}'


def _tastatur_sio(opt, wert):
    """PRG 710-1: Die Tastatur teilt sich SIO (5CH bis 5FH) und Takt (58H) mit den Druckern."""
    if wert('SYSTEM_GERAET_PRG710_1') != 'y':
        return

    def port(name):
        text = wert(name)
        return None if name not in opt or _port(text) else int(text.rstrip('hH') or '0', 16)
    for geraet in ('TTY', 'LPT', 'UC1'):
        uebertragung = wert(f'SYSTEM_SERIAL_IOB{geraet}')
        if not treiber(uebertragung):
            continue
        for teil in ('DAT', 'STA'):
            name = f'SYSTEM_SERIAL_{geraet}{teil}'
            # Der Koppeltreiber stellt Interruptvektor und Betriebsart der ganzen SIO ein (bioschdc.mac).
            if port(name) in ((0x5C, 0x5D, 0x5E, 0x5F) if geraet == 'UC1' else (0x5E, 0x5F)):
                yield f'{opt[name].label}: „{wert(name)}“ geht nicht: dort hängt am PRG 710-1 die Tastatur'
                break
        for teil in ('CTS', 'CTR'):
            name = f'SYSTEM_SERIAL_{geraet}{teil}'
            if port(name) == 0x58 and uebertragung[-2:-1] != '1':
                yield f'{opt[name].label}: Kanal 58h taktet am PRG 710-1 auch die Tastatur, dort gehen nur 9600 Baud'
                break


def pruefe(kconfig, config):
    """Was an der Konfiguration nicht geht, als Liste fertiger Sätze (leer = in Ordnung)."""
    opt = {c.name: c for c in optionen(kconfig)}

    def wert(name):
        return (config.get(PREFIX + name) or '').strip()

    maengel = []
    for name, cfg in opt.items():
        if cfg.config_type == 'string':
            fehler = PRUEFER[cfg.pruefe](wert(name)) if cfg.pruefe else ''
            if fehler:
                maengel.append(f'{cfg.label}: {fehler}')
            continue
        an = wert(name) == 'y'
        if an and cfg.gesperrt:
            maengel.append(f'„{cfg.label}“ geht nicht: {cfg.gesperrt}')
        for bedingung, gilt, wort in ((cfg.braucht, an, ''), (cfg.ohne_braucht, not an, 'Ohne ')):
            if bedingung and gilt and wert(bedingung[0]) != 'y':
                maengel.append(f'{wort}„{cfg.label}“ braucht „{opt[bedingung[0]].label}“: '
                               f'{bedingung[1]}')
        if an and cfg.nicht_mit and wert(cfg.nicht_mit[0]) == 'y':
            maengel.append(f'„{cfg.label}“ geht nicht mit „{opt[cfg.nicht_mit[0]].label}“: '
                           f'{cfg.nicht_mit[1]}')
    maengel += _geraete(opt, wert)
    maengel += _nanos_karten(opt, wert)
    maengel += _gide_adresse(opt, wert)
    maengel += _tastatur_sio(opt, wert)
    return maengel
