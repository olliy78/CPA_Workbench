"""Jede Kombination aus kombinationen.py bauen, starten und eine Datei schreiben lassen."""

import gzip
import json
import os
import re
import subprocess

import pytest
from conftest import PROJEKT, bau_config, kopiere_projekt
from cpa_builder import CPABuilder
from kombinationen import VARIANTEN, alle_paare
from test_bau_und_boot import MASCHINEN

LAUFWERKE = {'10540': 'K5600.10', '10580': 'K5600.20', '11580': 'K5601', '00877': 'MF3200',
             '10877': 'MF6400', '0': 'none'}
KARTEN = {'CONFIG_SYSTEM_RAMDISK_RAF': {'raf': 'raf128'}, 'CONFIG_SYSTEM_RAMDISK_EM256': {'em': 'em256'}}
#: Die EM256 gibt es im Emulator nur am A5120.
KARTEN_1715 = {'CONFIG_SYSTEM_RAMDISK_RAF': {'raf': 'raf128'}}


@pytest.fixture(scope='session')
def bauplatz(tmp_path_factory):
    """Ein Projekt je Testprozess; CPABAS, CCP und BDOS hängen nicht an der Konfiguration."""
    ordner = kopiere_projekt(tmp_path_factory.mktemp('kombi') / 'projekt')
    zeilen, je_variante = [], {}
    builder = CPABuilder(str(ordner), log_callback=zeilen.append)
    original = builder._build_modules

    def einmal(quellen, ziel):
        module = je_variante.setdefault(tuple(quellen.values()), {})
        if not module:
            original(quellen, ziel)
            module.update({m: open(os.path.join(ziel, m + '.erl'), 'rb').read() for m in quellen})
        for m, inhalt in module.items():
            with open(os.path.join(ziel, m + '.erl'), 'wb') as f:
                f.write(inhalt)
    builder._build_modules = einmal
    return ordner, builder, zeilen


def laufwerke(config):
    typen = [next((LAUFWERKE[t] for t in LAUFWERKE
                   if config.get(f'CONFIG_SYSTEM_DRIVE_{lw}_{t}') == 'y'), 'K5601') for lw in 'ABCD']
    anzahl = next((n for n in range(1, 5) if config.get(f'CONFIG_SYSTEM_ANZDISK_{n}') == 'y'), 4)
    return typen[:anzahl] + ['none'] * (4 - anzahl)


def gide_platte(wurzel, ziel):
    """Formatierte Platte aus dem Emulator, je Testprozess eine Kopie; Nullen belegen keinen Platz."""
    quelle = os.path.join(wurzel, 'disks', 'a5120_cpa_gide', 'a5120_cpa_gide_platte_256M.img.gz')
    if not os.path.exists(ziel) and os.path.exists(quelle):
        with gzip.open(quelle) as f, open(ziel, 'wb') as z:
            while block := f.read(1 << 16):
                z.write(block) if any(block) else z.seek(len(block), 1)
            z.truncate()
    return str(ziel) if os.path.exists(ziel) else None


@pytest.mark.kombi
@pytest.mark.parametrize('variante, nr', [(v, n) for v in VARIANTEN for n in range(len(alle_paare(v)))])
def test_kombination(bauplatz, variante, nr):
    projekt, builder, zeilen = bauplatz
    satz = alle_paare(variante)[nr]
    config = {**bau_config(variante), **satz}
    print({n[len('CONFIG_SYSTEM_'):]: w for n, w in satz.items() if w})
    zeilen.clear()
    builder.clean()
    CPABuilder.save_config(config, str(projekt / '.config'))
    builder.run_patch_mac(str(projekt / '.config'), variante, 'patch')
    builder.build('diskimagehfe', config)

    protokoll = CPABuilder._ohne_steuerzeichen('\n'.join(zeilen)).split('[STEP 5]')[1]
    ende, vektoren = (int(re.search(t + r'[ .]+(\w+)', protokoll).group(1), 16)
                      for t in ('BIOS endet auf', 'Interruptsaeule beginnt auf'))
    assert ende <= vektoren

    emulator = CPABuilder(str(PROJEKT), log_callback=lambda _: None).find_disktool_app()
    if emulator is None:
        pytest.skip('gebaut, aber nicht gestartet: k1520emu nicht gefunden')
    python, haupt = emulator
    wurzel = os.path.dirname(os.path.dirname(os.path.dirname(haupt)))
    ausbau = {'drive_types': laufwerke(config)}
    karten = KARTEN_1715 if variante.endswith('1715') else KARTEN
    for option, karte in karten.items():
        if config.get(option) == 'y':
            ausbau.update(karte)
    maschine, format_ = MASCHINEN[variante]
    zeilen_schirm = 24
    if config.get('CONFIG_SYSTEM_BAB_1') == 'y':
        maschine, zeilen_schirm = 'pc1715-k7221', 16
    if config.get('CONFIG_SYSTEM_STATUSZEILE_TEXT') == 'y':
        zeilen_schirm += 1
    gide = next((n for n in range(1, 9) if config.get(f'CONFIG_SYSTEM_ANZGIDE_{n}') == 'y'), 0)
    if variante == 'gide_a5120' or gide or config.get('CONFIG_SYSTEM_RTCGUNX') == 'y':
        ausbau['gide'] = {'basis': int(config['CONFIG_SYSTEM_GIDEADR'].rstrip('h'), 16), 'rtc': True,
                          'abbild': gide_platte(wurzel, projekt.parent / 'platte.img')}
        gide = gide and ausbau['gide']['abbild'] is not None
    # Erstes GIDE-Laufwerk: nach den Diskettenlaufwerken, frühestens C:.
    c = 'CDE'[max(2, *(i for i, t in enumerate(ausbau['drive_types'], 1) if t != 'none')) - 2]
    # Ohne Karte wird der Warmstart zum Kaltstart, und der kann hängen (nicht in src/_cpa). Karten, die der
    # Emulator nicht kennt, lassen sich in dieser Einstellung nur bis dahin prüfen.
    ohne_warmstart = (config.get('CONFIG_SYSTEM_WARMSTART_RAM') == 'y'
                      and not variante.startswith('cpa_')
                      and not any(config.get(k) == 'y' for k in karten))
    lauf = subprocess.run(
        [python, PROJEKT / 'tests' / 'emulator_lauf.py',
         wurzel, maschine, format_,
         projekt / 'build' / 'cpadisk.hfe', 'save 1 neu.com', 'dir neu.*',
         # PIP endet mit einem Warmstart: der CCP wird überschrieben und neu geholt.
         *([] if ohne_warmstart else ['pip alt.com=neu.com', 'dir alt.*']),
         *([f'dir {c}:'] if gide else []), 'era neu.com', 'dir neu.*'],
        capture_output=True, text=True, cwd=projekt, timeout=110,
        env=dict(os.environ, CPA_EMU_AUSBAU=json.dumps(ausbau),
                 CPA_EMU_ZEILEN=str(zeilen_schirm)))
    assert lauf.returncode == 0, lauf.stderr[-3000:]
    # Nur die Ausgaben von DIR; nach einem Kaltstart steht dort kein früherer Prompt.
    schirme = [s.upper().rsplit('>', 2)[-2] for s in json.loads(lauf.stdout)[2:]]
    platte = schirme.pop(1 if ohne_warmstart else 3) if gide else ''
    assert not gide or re.search(rf'{c}: @OS +COM', platte), platte
    schirme = schirme[::2]
    assert re.search(r'A: NEU +COM', schirme[0]), schirme[0]
    assert ohne_warmstart or re.search(r'A: ALT +COM', schirme[1]), schirme[1]
    assert 'NO FILE' in schirme[-1], schirme[-1]
