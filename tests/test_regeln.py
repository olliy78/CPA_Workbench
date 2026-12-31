"""Was die Systemkonfigurationen der Varianten zulassen (tools/cpa_regeln.py, Kconfig.system)."""

import os

import pytest
from conftest import PROJEKT, bau_config
from cpa_builder import CPABuilder
from cpa_kconfig_parser import parse_kconfig
from cpa_regeln import optionen, pruefe
from kombinationen import VARIANTEN
from patch_mac import parse_kconfig_system

S = 'CONFIG_SYSTEM_'
alle = pytest.mark.parametrize('variante', VARIANTEN)


@pytest.fixture
def variante():
    return 'bc_a5120'


@pytest.fixture
def kconfig(variante):
    return parse_kconfig(str(PROJEKT / 'config' / variante / 'Kconfig.system'))


@pytest.fixture
def grund(projekt, monkeypatch, variante):
    """Konfiguration, wie sie in den ausgelieferten Quellen steht."""
    monkeypatch.chdir(projekt)
    builder = CPABuilder(str(projekt), log_callback=lambda _: None)
    CPABuilder.save_config({f'CONFIG_VARIANT_{variante}': 'y'}, '.config')
    builder.run_patch_mac('.config', variante, 'extract')
    return CPABuilder.load_config('.config')


@alle
def test_ausgelieferte_quellen_sind_zulaessig(kconfig, grund):
    assert pruefe(kconfig, grund) == []


@alle
def test_auslesen_und_zurueckschreiben_aendert_kein_byte(projekt, grund, variante):
    """Auch nicht an Umlauten in Latin-1 und am ^Z der alten Quellen."""
    quellen = projekt / 'src' / variante
    vorher = {p.name: p.read_bytes() for p in quellen.iterdir() if p.is_file()}
    CPABuilder(str(projekt), log_callback=lambda _: None).run_patch_mac('.config', variante, 'patch')
    assert vorher == {p.name: p.read_bytes() for p in quellen.iterdir() if p.is_file()}


@alle
def test_verweise_der_regeln_gibt_es(kconfig):
    namen = {o.name for o in optionen(kconfig)}
    for o in optionen(kconfig):
        for regel in filter(None, (o.braucht, o.ohne_braucht, o.nicht_mit)):
            assert regel[0] in namen and regel[1], o.name


@alle
def test_zusaetze_stoeren_die_zuordnung_zu_den_quellen(kconfig, variante):
    """patch_mac.py liest dieselbe Datei mit eigenem Parser."""
    zugeordnet = {o['config_name'] for o in
                  parse_kconfig_system(str(PROJEKT / 'config' / variante / 'Kconfig.system'))}
    assert zugeordnet == {o.name for o in optionen(kconfig) if 'source=' in o.help_text}


@alle
def test_gesperrtes_wird_gemeldet(kconfig, grund):
    gesperrt = [o for o in optionen(kconfig) if o.gesperrt]
    assert 'SYSTEM_DRIVE_A_10540' in {o.name for o in gesperrt}
    for o in gesperrt:
        assert any(o.gesperrt in m for m in pruefe(kconfig, {**grund, f'CONFIG_{o.name}': 'y'}))


def vergleiche(kconfig, grund, werte, teil):
    maengel = pruefe(kconfig, {**grund, **{S + n: w for n, w in werte.items()}})
    if teil is None:
        assert maengel == []
    else:
        assert len(maengel) == 1 and teil in maengel[0]


@pytest.mark.parametrize('werte, teil', [
    ({'MONITOR': 'y', 'STOP_FUNCTION': None}, 'STOP'),
    ({'MONITOR': 'y', 'STOP_FUNCTION': 'y'}, None),
    ({'FORMATERKENNUNG': None, 'FORMATBOOT': None}, 'Systemspur'),
    ({'FORMATERKENNUNG': None, 'FORMATBOOT': 'y'}, None),
    ({'SERIAL_TTYDAT': '50'}, '„50h“'),                     # baut, wäre aber Port 32h
    ({'SERIAL_TTYDAT': '5e'}, '„5eh“'),
    ({'SERIAL_TTYDAT': 'a1h'}, '„0a1h“'),
    ({'SERIAL_TTYDAT': '0a1h'}, None),
    ({'SERIAL_TTYDAT': '123h'}, 'keine Portadresse'),
    ({'SERIAL_TTYDAT': 'xyz'}, 'keine Portadresse'),
    ({'SERIAL_TTYDAT': None}, 'Adresse fehlt'),
    ({'SERIAL_TTYDAT': None, 'SERIAL_IOBTTY': '0'}, None),
    ({'SERIAL_IOBTTY': '01812'}, 'Typ 2'),
    ({'SERIAL_IOBTTY': '01814'}, 'Typ 4'),
    ({'SERIAL_IOBTTY': '00009'}, 'Typ 9'),
    ({'SERIAL_IOBTTY': '1811'}, 'PSCBT'),
    ({'SERIAL_IOBTTY': '22721'}, None),
    ({'SERIAL_IOBTTY': '00005'}, None),
    ({'SERIAL_IOBTTY': '00005', 'SERIAL_IOBLPT': '00007'}, 'gehen nicht zusammen'),
    ({'SERIAL_IOBTTY': '00007', 'SERIAL_IOBLPT': '00008'}, None),
    ({'SERIAL_IOBUC1': '00005'}, 'PIO'),
    ({'SERIAL_UC1BFL': '300'}, '0 bis 255'),
    ({'SERIAL_UC1BFL': '0ffh'}, None),
    ({'DATUM': 'y'}, 'Uhr'),
    ({'DATUM': 'y', 'BCD_UHR': 'y'}, None),
    ({'WARMSTART_KOPIE': None, 'WARMSTART_RAM': 'y'}, None),
    ({'WARMSTART_KOPIE': None, 'WARMSTART_RAM': 'y', 'RAMDISK_OSS': None, 'RAMDISK_NONE': 'y'},
     'Laufwerk M:'),
    ({'WARMSTART_KOPIE': None, 'WARMSTART_KALT': 'y'}, 'hängen'),
    ({'NANOS_ADR1': '0c4h'}, '0 oder 8'),
    ({'NANOS_ADR2': '0c0h'}, None),                         # nur eine Karte in Gebrauch
    ({'NANOS_ADR2': '0C0h', 'RAMDISK_NANOS': 'y', 'NANOS_1': None, 'NANOS_2': 'y'}, 'verschiedene'),
    ({'AUTOEXEC_STR': 'dir'}, '„DIR“'),
    ({'AUTOEXEC_STR': "DIR 'X"}, 'Apostrophe'),
    ({'AUTOEXEC_STR': 'DIR Ä'}, 'Umlaute'),
    ({'AUTOEXEC_STR': 'X' * 116}, None),
    ({'AUTOEXEC_STR': 'X' * 117}, '116 Zeichen'),
    ({'AUTOEXEC_STR': None}, None),
])
def test_einzelne_regeln(kconfig, grund, werte, teil):
    vergleiche(kconfig, grund, werte, teil)


NANOS = {'RAMDISK_NONE': None, 'RAMDISK_OSS': None, 'RAMDISK_NANOS': 'y', 'NANOS_1': None}


@pytest.mark.parametrize('variante, werte, teil', [
    ('bc_a5120_920615', {'SERIAL_IOBTTY': '01813'}, 'möglich sind 0, 1 und 5'),
    ('cpa_a5120', {'SERIAL_IOBTTY': '11742'}, None),
    ('cpa_a5120', {'SERIAL_IOBTTY': '00005', 'SERIAL_IOBLPT': '00009'}, None),
    ('cpa_a5120', {'SERIAL_IOBTTY': '00007', 'SERIAL_IOBLPT': '00008'}, 'gehen nicht zusammen'),
    ('cpa_a5120', {'SERIAL_IOBUC1': '01812'}, 'Typ 2'),
    ('cpa_a5120', {'MONITOR': 'y', 'STOP_FUNCTION': None}, None),
    ('cpa_a5120', {'WARMSTART_KOPIE': None, 'WARMSTART_KALT': 'y'}, 'löscht M:'),        # Vorgabe ist OSS
    ('cpa_a5120', {'WARMSTART_KOPIE': None, 'WARMSTART_KALT': 'y', 'RAMDISK_OSS': None, 'RAMDISK_NONE': 'y'}, None),
    ('bc_a5120_920615', {'SERIAL_IOBTTY': '00006'}, 'möglich sind 0, 1 und 5'),
    ('bc_a5120_920615', {'SERIAL_IOBTTY': '00005'}, None),
    ('bc_a5120_920615', {'SERIAL_IOBUC1': '01813'}, 'möglich sind 0 und 1'),
    ('bc_a5120_920615', {'WARMSTART_KOPIE': None, 'WARMSTART_RAM': 'y'}, 'EM256'),
    ('bc_a5120_920615', {'MONITOR': None}, None),
    ('bc_a5120_920615', {'MONITOR': None, 'MEMORY_PROTECTION': 'y'}, 'im Monitor'),
    ('bc_a5120_920615', {'WARMSTART_KOPIE': None, 'WARMSTART_KALT': 'y'}, 'hängen'),
    ('pc_1715', {'SERIAL_IOBTTY': '00005'}, 'möglich sind 0, 1, 7 und 8'),
    ('pc_1715', {'SERIAL_IOBTTY': '00007', 'SERIAL_IOBLPT': '00008'}, None),
    ('pc_1715', {'SERIAL_IOBUC1': '01813'}, 'möglich sind 0 und 1'),
    ('pc_1715', {'MONITOR': 'y', 'STOP_FUNCTION': None}, 'STOP'),
    ('pc_1715', {'STATUSZEILE_STR': 'X' * 17}, None),
    ('pc_1715', {'STATUSZEILE_STR': 'X' * 18}, '17 Zeichen'),
    ('pc_1715', {'STATUSZEILE_STR': None}, None),
    ('pc_1715', {'STATUSZEILE_ON': None, 'STATUSZEILE_TEXT': 'y'}, None),
    ('pc_1715', {'STATUSZEILE_ON': None, 'STATUSZEILE_TEXT': 'y', 'BAB_2': None, 'BAB_1': 'y'}, 'X12'),
    ('gide_a5120', {'BCD_UHR': 'y'}, 'derselben Stelle'),
    ('gide_a5120', {'BCD_UHR': 'y', 'RTCGUNX': None}, None),
    ('gide_a5120', {'FORMATERKENNUNG': None}, 'Systemspur'),
    ('gide_a5120', {'MONITOR': 'y'}, 'STOP'),
    ('gide_a5120', {'GIDEADR': 'd0'}, '„0d0h“'),
    ('gide_a5120', {'WARMSTART_KOPIE': None, 'WARMSTART_RAM': 'y'}, 'Laufwerk M:'),
    ('cpa_a5120', {'RTCGUNX': 'y', 'BCD_UHR': None, 'GIDEADR': '0d5h'}, 'letzte Ziffer muss 0'),
    ('cpa_a5120', {'RTCGUNX': 'y', 'BCD_UHR': 'y'}, 'derselben Stelle'),
    ('cpa_a5120', {'ANZGIDE_0': None, 'ANZGIDE_8': 'y', **NANOS, 'NANOS_3': 'y'}, 'NANOS-Karte 3'),
    ('cpa_a5120', {'ANZGIDE_0': None, 'ANZGIDE_8': 'y', **NANOS, 'NANOS_2': 'y'}, None),
    ('cpa_a5120', {**NANOS, 'NANOS_3': 'y'}, None),
    ('cpa_k8915', {'SERIAL_IOBUC1': '01811', 'SERIAL_UC1DAT': '40h', 'SERIAL_UC1STA': '41h'}, None),
    ('cpa_k8915', {'SERIAL_IOBUC1': '01811', 'SERIAL_UC1DAT': '50h', 'SERIAL_UC1STA': '41h'}, 'Tastatur'),
    ('cpa_k8915', {'SERIAL_IOBTTY': '00005'}, 'möglich sind'),
    ('cpa_prg710', {'SERIAL_IOBUC1': '01811', 'SERIAL_UC1DAT': '50h', 'SERIAL_UC1STA': '51h'}, None),
    ('cpa_prg710', {'SERIAL_IOBUC1': '01811', 'SERIAL_UC1DAT': '5ch', 'SERIAL_UC1STA': '5dh'}, 'Tastatur'),
    ('cpa_prg710', {'SERIAL_IOBTTY': '11710', 'SERIAL_TTYDAT': '5eh'}, 'Tastatur'),
    ('cpa_prg710', {'SERIAL_IOBTTY': '11740', 'SERIAL_TTYCTS': '58h'}, '9600'),
    ('cpa_prg710', {'SERIAL_IOBTTY': '11740', 'SERIAL_TTYDAT': '5eh', 'SERIAL_TTYCTS': '58h',
                    'GERAET_PRG710_1': None, 'GERAET_PRG710': 'y'}, None),
])
def test_regeln_der_anderen_varianten(kconfig, grund, werte, teil):
    vergleiche(kconfig, grund, werte, teil)


def test_builder_baut_unzulaessiges_nicht(projekt, grund):
    builder = CPABuilder(str(projekt), log_callback=lambda _: None)
    with pytest.raises(RuntimeError, match='geht nicht.*STOP'):
        builder.build('os', {**grund, S + 'MONITOR': 'y', S + 'STOP_FUNCTION': None})
    assert not os.path.exists(projekt / 'build' / '@os.com')


# ── Länge des BIOS ──────────────────────────────────────────────────────────

def test_ueberlauf_wird_erkannt():
    zeile = '* Vereinbarung von "biosln" vergroessern um   \x0830\n'
    assert CPABuilder._bios_ueberlauf(zeile) == 0x30
    assert CPABuilder._bios_ueberlauf('* BIOS endet auf ............  \x080F6A4') == 0


def test_ablehnung_durch_das_bios_ist_ein_fehler():
    with pytest.raises(RuntimeError, match='nur eine RAM-Floppy erlaubt'):
        CPABuilder._pruefe_bios_meldungen(
            '    * nur eine RAM-Floppy erlaubt!\n    * Neuuebersetzung notwendig!\n')


#: Reicht ohne Korrektur 76 Bytes in die Interruptvektoren und startete deshalb nicht.
ZU_LANG = {'CPUCLK_25': None, 'CPUCLK_40': 'y', 'FDC_K5122': None, 'FDC_K5120': 'y',
           'CRT_K7024': None, 'CRT_DSY5': 'y', 'STOP_FUNCTION': 'y', 'MONITOR': 'y',
           'DRIVE_B_10540': None, 'DRIVE_B_11580': 'y', 'DRIVE_C_10580': None, 'DRIVE_C_10877': 'y',
           'DRIVE_D_0': None, 'DRIVE_D_11580': 'y', 'BCD_UHR': 'y', 'UMLAUT_ENCODING': 'y',
           'FORMATBOOT': 'y', 'SERIAL_IOBLPT': '01813', 'SERIAL_LPTDAT': '52h',
           'SERIAL_LPTSTA': '53h', 'SERIAL_LPTCTS': '0ch', 'SERIAL_LPTCTR': '0ch',
           'SERIAL_IOBUC1': '11710', 'SERIAL_UC1DAT': '52h', 'SERIAL_UC1STA': '53h',
           'SERIAL_UC1BFL': '100'}


@pytest.mark.bau
def test_zu_kurz_geschaetztes_bios_wird_nachgebessert(projekt, grund):
    zeilen = []
    builder = CPABuilder(str(projekt), log_callback=zeilen.append)
    config = {**grund, **bau_config('bc_a5120'), **{S + n: w for n, w in ZU_LANG.items()}}
    CPABuilder.save_config(config, str(projekt / '.config'))
    builder.run_patch_mac(str(projekt / '.config'), 'bc_a5120', 'patch')
    quelle = (projekt / 'src' / 'bc_a5120' / 'bios.mac').read_bytes()
    builder.build('os', config)
    protokoll = ''.join(zeilen)
    assert 'BIOS-Code zu lang' in protokoll and 'biosln um 96 Bytes' in protokoll
    # STEP 5 übersetzt die nachgebesserte Kopie, die Quelle bleibt, wie sie ist.
    assert 'BIOS-Code zu lang' not in protokoll.split('[STEP 5]')[1]
    assert (projekt / 'src' / 'bc_a5120' / 'bios.mac').read_bytes() == quelle
