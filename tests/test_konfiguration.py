"""Kconfig-Parser, .config und der Weg der Werte in die Assembler-Quellen und zurück."""

import sys

import patch_mac
import pytest
from conftest import PROJEKT, VARIANTEN
from cpa_builder import CPABuilder
from cpa_kconfig_parser import KconfigChoice, KconfigConfig, KconfigMenu, parse_kconfig
from patch_mac import parse_kconfig_system


@pytest.fixture
def patch(projekt, monkeypatch):
    """patch_mac.py im eigenen Prozess (schneller und in der Abdeckung sichtbar)."""
    monkeypatch.chdir(projekt)

    def lauf(modus, variante):
        monkeypatch.setattr(sys, 'argv', ['patch_mac.py', modus, '.config', variante])
        patch_mac.main()
    return lauf


def elemente(kconfig):
    """(Choices, einzelne Configs) einer Kconfig, aus allen Menüs."""
    wahlen, einzelne = [], []

    def sammle(kinder):
        for k in kinder:
            if isinstance(k, KconfigMenu):
                sammle(k.children)
            elif isinstance(k, KconfigChoice):
                wahlen.append([c.name for c in k.configs if not c.name.startswith('HINT_')])
            elif isinstance(k, KconfigConfig) and not k.name.startswith('HINT_'):
                einzelne.append(k)
    sammle(kconfig.children)
    return wahlen, einzelne


def test_parser(tmp_path):
    datei = tmp_path / 'Kconfig'
    datei.write_text('''mainmenu "Titel"
menu "Menue"
choice
    prompt "Wahl"
    default B
    config A
        bool "erste"
    config B
        bool "zweite"
        help
            source=x.mac b=1
            Hilfe zu B
endchoice
config TEXT
    string "Text"
    default "abc"
endmenu
config SCHALTER
    bool "Schalter"
    default y
''', encoding='utf-8')
    k = parse_kconfig(str(datei))
    menue, schalter = k.children
    assert (menue.title, schalter.name, schalter.config_type, schalter.default) == (
        'Menue', 'SCHALTER', 'bool', 'y')
    wahl, text = menue.children
    assert (wahl.prompt, wahl.default, [c.label for c in wahl.configs]) == (
        'Wahl', 'B', ['erste', 'zweite'])
    assert 'Hilfe zu B' in wahl.configs[1].help_text
    assert (text.config_type, text.default.strip('"')) == ('string', 'abc')


def test_config_datei_hin_und_zurueck(tmp_path):
    datei = str(tmp_path / '.config')
    werte = {'CONFIG_VARIANT_x': 'y', 'CONFIG_AUS': None, 'CONFIG_TEXT': 'dir a: "x"'}
    CPABuilder.save_config(werte, datei)
    gelesen = CPABuilder.load_config(datei)
    assert gelesen['CONFIG_VARIANT_x'] == 'y'
    assert gelesen.get('CONFIG_AUS') is None
    assert gelesen['CONFIG_TEXT'].replace('\\"', '"') == 'dir a: "x"'
    assert CPABuilder.load_config(str(tmp_path / 'fehlt')) == {}


@pytest.mark.parametrize('variante', VARIANTEN)
def test_jede_option_zeigt_auf_eine_vorhandene_quelle(variante):
    pfad = PROJEKT / 'config' / variante / 'Kconfig.system'
    if not pfad.exists():
        pytest.skip('Variante ohne Systemkonfiguration')
    optionen = parse_kconfig_system(str(pfad))
    assert optionen
    vorhanden = {p.name.lower() for p in (PROJEKT / 'src' / variante).iterdir()}
    fehlend = {o['source'] for o in optionen if o['source'].lower() not in vorhanden}
    assert not fehlend


@pytest.mark.parametrize('variante', ['bc_a5120', 'gide_a5120', 'pc_1715', 'cpa_a5120', 'cpa_pc1715'])
def test_jede_auswahl_ueberlebt_schreiben_und_lesen(projekt, patch, variante):
    """Jede Option jeder Auswahl und jeder Schalter in beiden Stellungen, mehrere je Runde."""
    kconfig = projekt / 'config' / variante / 'Kconfig.system'
    wahlen, einzelne = elemente(parse_kconfig(str(kconfig)))
    zugeordnet = {o['config_name'] for o in parse_kconfig_system(str(kconfig))}
    datei = str(projekt / '.config')
    fehler = []
    for runde in range(max([2, *map(len, wahlen)])):
        soll = {f'CONFIG_VARIANT_{variante}': 'y'}
        for namen in wahlen:
            for i, n in enumerate(namen):
                soll[f'CONFIG_{n}'] = 'y' if i == runde % len(namen) else None
        for i, e in enumerate(einzelne):
            if e.config_type == 'bool':
                soll[f'CONFIG_{e.name}'] = 'y' if (i + runde) % 2 else None
        for lw in 'ABCD':                       # ohne Laufwerk gibt es nichts zu prüflesen
            if soll.get(f'CONFIG_SYSTEM_DRIVE_{lw}_0') == 'y' and f'CONFIG_SYSTEM_VERIFY_{lw}' in soll:
                soll[f'CONFIG_SYSTEM_VERIFY_{lw}'] = None
        CPABuilder.save_config(soll, datei)
        patch('patch', variante)
        CPABuilder.save_config({f'CONFIG_VARIANT_{variante}': 'y'}, datei)
        patch('extract', variante)
        ist = CPABuilder.load_config(datei)
        fehler += [(runde, n, w, ist.get(n)) for n, w in soll.items()
                   if n[len('CONFIG_'):] in zugeordnet and ist.get(n) != w]
    assert not fehler


@pytest.mark.parametrize('ohne, mit', [('11580', '13580'), ('10540', '12540'), ('00877', '02877'),
                                       ('0', '0')])
def test_prueflesen_steckt_im_laufwerkstyp(ohne, mit):
    assert patch_mac.mit_zuschlag(ohne, 2000, True) == mit
    assert patch_mac.mit_zuschlag(mit, 2000, True) == mit
    assert patch_mac.mit_zuschlag(mit, 2000, False) == ohne


@pytest.mark.parametrize('variante, name, wert', [
    ('bc_a5120', 'SYSTEM_SERIAL_TTYDAT', '14h'),
    ('gide_a5120', 'SYSTEM_GIDEADR', '80h'),
    ('gide_a5120', 'SYSTEM_VERSJ', '26'),
])
def test_textwerte_ueberleben_schreiben_und_lesen(projekt, patch, variante, name, wert):
    datei = str(projekt / '.config')
    CPABuilder.save_config({f'CONFIG_VARIANT_{variante}': 'y'}, datei)
    patch('extract', variante)
    config = CPABuilder.load_config(datei)
    assert config[f'CONFIG_{name}'] != wert
    config[f'CONFIG_{name}'] = wert
    CPABuilder.save_config(config, datei)
    patch('patch', variante)
    CPABuilder.save_config({f'CONFIG_VARIANT_{variante}': 'y'}, datei)
    patch('extract', variante)
    assert CPABuilder.load_config(datei)[f'CONFIG_{name}'] == wert
