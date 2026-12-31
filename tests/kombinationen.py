"""Kombinationen der Systemoptionen einer Variante: jedes Paar zulässiger Werte kommt vor.

Einzeln geprüfte Optionen reichen nicht: beim bc_a5120 ließen sich 24 von 64 Kombinationen aus lauter für sich
funktionierenden Optionen ursprünglich nicht übersetzen, andere starteten nicht.
Was zulässig ist, sagt die Kconfig.system.  Fällt dort eine Sperre weg, ist die Option hier dabei.
"""

import functools
import hashlib
import itertools
import json
import os
import random

from conftest import PROJEKT
from cpa_kconfig_parser import KconfigChoice, KconfigMenu, parse_kconfig
from cpa_regeln import optionen, pruefe

VARIANTEN = ['bc_a5120', 'bc_a5120_920615', 'cpa_a5120', 'cpa_k8915', 'cpa_pc1715', 'cpa_prg710', 'gide_a5120', 'pc_1715']

PORTS = {'V24': ('50h', '51h', '0ch', '0ch'), 'IFSS': ('5eh', '5fh', '58h', '58h'),
         'IFSS2': ('52h', '53h', '0ch', '0ch'), 'PIO': ('54h', '56h', '0', '0'),
         # PC 1715
         'P-DRUCKER': ('0ch', '0eh', '08h', '08h'), 'P-V24': ('0dh', '0fh', '09h', '09h'),
         'P-IFSSA': ('14h', '16h', '10h', '11h'), 'P-IFSSB': ('15h', '17h', '12h', '12h'),
         # K8915
         'K-V24': ('40h', '41h', '48h', '48h'), 'K-DRUCKER': ('42h', '43h', '4ah', '4ah'),
         'K-DFUE': ('50h', '51h', '58h', '58h'),
         # PRG 710 und 710-1, der Hauptdrucker nur am 710
         'R-V24': ('50h', '51h', '5ah', '5ah'), 'R-ZIFSS': ('5ch', '5dh', '58h', '58h'),
         'R-HAUPT': ('5eh', '5fh', '58h', '58h')}


def geraet(name, typ, ports='V24'):
    werte = dict(zip(('DAT', 'STA', 'CTS', 'CTR'), PORTS[ports]))
    return {f'SYSTEM_SERIAL_IOB{name}': typ,
            **{f'SYSTEM_SERIAL_{name}{teil}': w for teil, w in werte.items()}}


# Als Paare, weil sich PIO-Treiber gegenseitig ausschließen.  Jeder Typ kommt an TTY und LPT vor.
DRUCKER = [{**geraet('TTY', *t), **geraet('LPT', *p)} for t, p in (
    (('0',), ('0',)),
    (('01811',), ('11710', 'IFSS')),
    (('11710', 'IFSS'), ('01813',)),
    (('01813',), ('01811', 'IFSS2')),
    (('00005', 'PIO'), ('11710', 'IFSS')),
    (('01811',), ('00005', 'PIO')),
    (('00006', 'PIO'), ('00006', 'PIO')),
    (('00007', 'PIO'), ('00008', 'PIO')),
    (('00008', 'PIO'), ('00007', 'PIO')))]
DRUCKER_ALLE = DRUCKER[:-2] + [{**geraet('TTY', *t), **geraet('LPT', *p)} for t, p in (
    (('00005', 'PIO'), ('00006', 'PIO')),
    (('00007', 'PIO'), ('00009', 'PIO')),
    (('00009', 'PIO'), ('00008', 'PIO')),
    (('11742', 'IFSS'), ('00005', 'PIO')),
    (('01811',), ('11742', 'IFSS')))]
UC1 = [geraet('UC1', '0'), geraet('UC1', '01811'), geraet('UC1', '11710', 'IFSS2'),
       geraet('UC1', '01813')]
DRUCKER_1715 = [{**geraet('TTY', *t), **geraet('LPT', *p)} for t, p in (
    (('0',), ('0',)),
    (('01811', 'P-DRUCKER'), ('0',)),
    (('01811', 'P-DRUCKER'), ('11710', 'P-IFSSA')),
    (('11710', 'P-IFSSA'), ('01811', 'P-DRUCKER')),
    (('00007', 'PIO'), ('00008', 'PIO')),
    (('00008', 'PIO'), ('01811', 'P-DRUCKER')))]
DRUCKER_1715_ALLE = DRUCKER_1715[:-2] + [{**geraet('TTY', *t), **geraet('LPT', *p)} for t, p in (
    (('00005', 'PIO'), ('00006', 'PIO')),
    (('00007', 'PIO'), ('00009', 'PIO')),
    (('00008', 'PIO'), ('01811', 'P-DRUCKER')),
    (('01811', 'P-DRUCKER'), ('11742', 'P-IFSSA')))]
# Die Kopplung braucht einen Kanal B.
UC1_1715 = [geraet('UC1', '0'), geraet('UC1', '01811', 'P-V24'), geraet('UC1', '11710', 'P-IFSSB')]
DRUCKER_K8915 = [{**geraet('TTY', *t), **geraet('LPT', *p)} for t, p in (
    (('0',), ('0',)),
    (('11710', 'K-DRUCKER'), ('01811', 'K-V24')),
    (('01813', 'K-V24'), ('11742', 'K-DFUE')),
    (('11742', 'K-DRUCKER'), ('01813', 'K-DFUE')),
    (('01811', 'K-DFUE'), ('11710', 'K-DRUCKER')))]
UC1_K8915 = [geraet('UC1', '0'), geraet('UC1', '01811', 'K-V24'), geraet('UC1', '11710', 'K-DRUCKER'),
             geraet('UC1', '01813', 'K-V24')]
DRUCKER_PRG = [{**geraet('TTY', *t), **geraet('LPT', *p)} for t, p in (
    (('0',), ('0',)),
    (('11710', 'R-ZIFSS'), ('01811', 'R-V24')),
    (('01813', 'R-V24'), ('11710', 'R-HAUPT')),
    (('11742', 'R-HAUPT'), ('01813', 'R-V24')),
    (('11742', 'R-V24'), ('11710', 'R-ZIFSS')))]
UC1_PRG = [geraet('UC1', '0'), geraet('UC1', '01811', 'R-V24'), geraet('UC1', '11710', 'R-ZIFSS'),
           geraet('UC1', '01813', 'R-V24')]
NANOS = [{f'SYSTEM_NANOS_ADR{i}': a for i, a in enumerate(satz, 1)}
         for satz in (('0c0h', '0c8h', '0d0h', '0d8h'), ('0a0h', '0a8h', '0b0h', '0b8h'))]
# RTC oder eigene Uhr, das Datum nur zu letzterer: drei Optionen, vier zulässige Fälle.
UHREN = [dict(zip(('SYSTEM_RTCGUNX', 'SYSTEM_BCD_UHR', 'SYSTEM_DATUM'), an))
         for an in (('y', None, None), (None, 'y', None), (None, 'y', 'y'), (None, None, None))]
TEXTE = [NANOS, [{'SYSTEM_SERIAL_UC1BFL': w} for w in ('20', '0ffh')],
         [{'SYSTEM_AUTOEXEC_STR': w} for w in ('DIR *.COM', '', 'DIR @OS.COM')],
         [{'SYSTEM_GIDEADR': w} for w in ('0d0h', '90h')],
         [{'SYSTEM_HDTIM': w} for w in ('1', '10')],
         [{'SYSTEM_L2BAHN': w} for w in ('0', '138')],
         [{'SYSTEM_STATUSZEILE_STR': w} for w in ('**CP/A**  AdW/IIR', '', 'PC 1715')]]


def _faktoren(kconfig, variante):
    """(Faktoren, Grundkonfiguration): je Faktor seine Werte, ein Wert ist ein Stück Konfiguration."""
    faktoren = []

    def sammle(elemente):
        for e in elemente:
            if isinstance(e, KconfigMenu):
                sammle(e.children)
            elif isinstance(e, KconfigChoice):
                faktoren.append([{c.name: 'y' if c is an else None for c in e.configs}
                                 for an in e.configs if not an.gesperrt])
            elif e.config_type == 'bool' and not e.name.startswith('HINT_'):
                faktoren.append([{e.name: w} for w in ((None,) if e.gesperrt else ('y', None))])
    sammle(kconfig.children)
    opt = {o.name: o for o in optionen(kconfig)}
    alle = variante.startswith('cpa_')
    geraete = ([DRUCKER_1715_ALLE if alle else DRUCKER_1715, UC1_1715] if variante.endswith('1715') else
               [DRUCKER_K8915, UC1_K8915] if variante.endswith('k8915') else
               [DRUCKER_PRG, UC1_PRG] if variante.endswith('prg710') else
               [DRUCKER_ALLE if alle else DRUCKER, UC1])
    for f in geraete + TEXTE:                             # nur Felder, die es in dieser Variante gibt
        if set(f[0]) <= set(opt):
            ohnehin = set(pruefe(kconfig, {}))  # nicht jede Variante hat alle Druckertreiber
            faktoren.append([w for w in f if set(pruefe(kconfig, als_config(w))) <= ohnehin])
    if 'SYSTEM_RTCGUNX' in opt:
        faktoren = [f for f in faktoren if not set(f[0]) <= set(UHREN[0])] + [UHREN]

    for f in faktoren:
        if 'SYSTEM_GERAET_PRG710' in f[0]:                 # am 710 sind alle Schnittstellen frei
            f.reverse()
    # Grundkonfiguration: Was etwas anderes voraussetzt, ist aus, das Vorausgesetzte an.  Dann
    # ist jeder Wert für sich zulässig, und was zu zweit nicht geht, liegt an genau diesem Paar.
    feinde = {o.nicht_mit[0] for o in opt.values() if o.nicht_mit}
    verlangt = {o.braucht[0] for o in opt.values() if o.braucht}
    grund = {}
    for f in faktoren:
        def guenstig(wert):
            an = [opt[n] for n, w in wert.items() if w == 'y']
            return not any(o.nicht_mit or o.braucht or o.name in feinde for o in an)
        moeglich = [w for w in f if guenstig(w)]
        grund.update(next((w for w in moeglich if any(w[n] == 'y' for n in verlangt & set(w))),
                          moeglich[0]))
    assert not pruefe(kconfig, als_config(grund)), pruefe(kconfig, als_config(grund))
    for f in faktoren:
        for w in f:
            assert not pruefe(kconfig, als_config({**grund, **w})), w
    return faktoren, grund


def als_config(werte):
    return {f'CONFIG_{n}': w for n, w in werte.items()}


@functools.cache
def alle_paare(variante):
    """Wie _berechne; das Rechnen dauert Sekunden je Variante und fiele sonst in jedem Testprozess neu an."""
    quellen = [PROJEKT / 'config' / variante / 'Kconfig.system', PROJEKT / 'tests' / 'kombinationen.py',
               *(PROJEKT / 'tools' / f for f in ('cpa_kconfig_parser.py', 'cpa_regeln.py'))]
    schluessel = hashlib.sha256(b'\0'.join(q.read_bytes() for q in quellen)).hexdigest()
    ablage = PROJEKT / 'tests' / '__pycache__' / f'kombinationen_{variante}.json'
    try:
        inhalt = json.loads(ablage.read_text())
        if inhalt['schluessel'] == schluessel:
            return inhalt['saetze']
    except (OSError, ValueError, KeyError):
        pass
    saetze = _berechne(variante)
    ablage.parent.mkdir(exist_ok=True)
    neu = ablage.with_suffix(f'.{os.getpid()}')         # mehrere Testprozesse schreiben gleichzeitig
    neu.write_text(json.dumps({'schluessel': schluessel, 'saetze': saetze}))
    neu.replace(ablage)
    return saetze


def _berechne(variante):
    """Kleine Menge vollständiger Konfigurationen, die alle Wertepaare enthält (gierig).

    Fester Startwert und nur ganze Zahlen: jeder Testprozess muss dieselbe Liste erhalten.
    """
    kconfig = parse_kconfig(str(PROJEKT / 'config' / variante / 'Kconfig.system'))
    (faktoren, grund), zufall = _faktoren(kconfig, variante), random.Random(1715)
    n = len(faktoren)
    offen = {(i, a, j, b) for i, j in itertools.combinations(range(n), 2)
             for a in range(len(faktoren[i])) for b in range(len(faktoren[j]))}
    verboten = {(i, a, j, b) for i, a, j, b in offen
                if pruefe(kconfig, als_config({**grund, **faktoren[i][a], **faktoren[j][b]}))}
    offen -= verboten

    def paare(wahl, k, v):
        return [(m, w, k, v) if m < k else (k, v, m, w) for m, w in wahl.items()]

    def neu(wahl, k, v):
        return sum(p in offen for p in paare(wahl, k, v))

    saetze = []
    while offen:
        i, a, j, b = min(offen)
        bester = None
        for _ in range(12):
            wahl = {i: a, j: b}
            for k in zufall.sample(range(n), n):
                if k not in wahl:
                    wahl[k] = max((v for v in range(len(faktoren[k]))
                                   if not any(p in verboten for p in paare(wahl, k, v))),
                                  key=lambda v: (neu(wahl, k, v), zufall.random()))
            gewinn = sum((x, wahl[x], y, wahl[y]) in offen
                         for x, y in itertools.combinations(range(n), 2))
            if bester is None or gewinn > bester[0]:
                bester = gewinn, wahl
        wahl = bester[1]
        offen -= {(x, wahl[x], y, wahl[y]) for x, y in itertools.combinations(range(n), 2)}
        satz = {}
        for k in range(n):
            satz.update(faktoren[k][wahl[k]])
        saetze.append(satz)

    # Drei Optionen können sich ausschließen, von denen je zwei zusammengehen (NANOS-RAM-Floppy, dritte Karte,
    # GIDE-Adresse).  Statt eines solchen Satzes kommen die, in denen je eine davon anders ist: damit bleibt jedes Paar.
    ergebnis, zusatz = [], []
    for satz in saetze:
        varianten = [satz]
        if pruefe(kconfig, als_config(satz)):
            ersatz = (next((s for s in ({**satz, **w} for w in f) if not pruefe(kconfig, als_config(s))), None)
                      for f in faktoren)
            varianten = [s for s in ersatz if s]
        ergebnis.append(als_config(varianten[0]))
        zusatz += [als_config(s) for s in varianten[1:]]
    return ergebnis + zusatz
