"""Echter Bau aller Varianten, Prüfung der Diskette und Start im Emulator."""

import json
import os
import re
import subprocess

import pytest
from conftest import VARIANTEN, bau_config
from cpa_builder import CPABuilder


def je_variante(namen):
    """Parameter je Variante, gleiche Variante im selben Prozess (baut nur einmal)."""
    return pytest.mark.parametrize(
        'variante', [pytest.param(v, marks=pytest.mark.xdist_group(v)) for v in namen])


def disktool(projekt, *args):
    exe = 'k1520disktool.exe' if os.name == 'nt' else 'k1520disktool'
    return subprocess.run([projekt / 'tools' / exe, *args], cwd=projekt / 'tools',
                          capture_output=True, text=True)


@pytest.mark.bau
@je_variante(VARIANTEN)
def test_bau(gebaut, variante):
    projekt, zeilen = gebaut(variante)
    build = projekt / 'ergebnis'
    groesse = 819200 if variante == 'pc_1715' else 813824
    assert (build / 'cpadisk.img').stat().st_size == groesse
    assert (build / 'cpadisk.hfe').read_bytes()[:8] in (b'HXCPICFE', b'HXCHFEV3')
    assert 10_000 < (build / '@os.com').stat().st_size < 20_000
    assert (build / 'bios.prn').stat().st_size > 100_000
    assert (build / 'k2526ul4.bin').exists() == (variante == 'gide_a5120')
    assert not [z for z in zeilen if z.startswith(('[FEHLER]', '[WARNUNG]'))]


@pytest.mark.bau
@je_variante(['bc_a5120'])
def test_zweiter_bau_wird_uebersprungen_bis_sich_eine_quelle_aendert(gebaut, variante):
    projekt, _ = gebaut(variante)
    zeilen = []
    builder = CPABuilder(str(projekt), log_callback=zeilen.append)
    paths = builder._paths(variante)
    assert builder._os_is_up_to_date(paths, paths['os_target'])
    ccp = projekt / 'tools' / 'rekonstruktion' / 'src' / 'ccp89.mac'
    stat = ccp.stat()
    os.utime(ccp, (stat.st_atime, stat.st_mtime + 1e6))
    try:
        assert not builder._os_is_up_to_date(paths, paths['os_target'])
    finally:
        os.utime(ccp, (stat.st_atime, stat.st_mtime))


@pytest.mark.bau
@je_variante(['bc_a5120'])
def test_scp_mit_echtem_greaseweazle(gebaut, variante):
    projekt, _ = gebaut(variante)
    builder = CPABuilder(str(projekt), log_callback=lambda _: None)
    try:
        builder._ensure_gw()
    except RuntimeError as fehler:
        pytest.skip(str(fehler))
    builder.build('diskimagescp', bau_config(variante, CONFIG_BUILD_LISTING='y'))
    assert (projekt / 'build' / 'cpadisk.scp').read_bytes()[:3] == b'SCP'


def pruefe_bootkopf(build):
    """Was der Urlader des PC 1715 laut Ladeliste holt, muss genau @os.com sein."""
    image = (build / 'cpadisk.img').read_bytes()
    system = (build / '@os.com').read_bytes()
    # Ab Satz 1 hintereinander: erst der Rest des Verzeichnisses, dann @OS.COM.
    verzeichnis, saetze = (int.from_bytes(image[p:p + 2], 'little') for p in (0x0E, 0x13))
    anfang = (1 + verzeichnis) * 128
    geladen = image[anfang:anfang + saetze * 128]
    assert geladen[:len(system)] == system
    assert len(geladen) - len(system) < 128


@pytest.mark.bau
@je_variante(['pc_1715'])
def test_bootkopf_laedt_das_ganze_system(gebaut, variante):
    projekt, _ = gebaut(variante)
    pruefe_bootkopf(projekt / 'ergebnis')


@pytest.mark.boot
def test_pc1715_startet_mit_mehr_als_104_saetzen(projekt):
    """Mit Monitor ist @os.com länger, als die Vorlage des Bootkopfs vorsieht."""
    from conftest import PROJEKT
    emulator = CPABuilder(str(PROJEKT), log_callback=lambda _: None).find_disktool_app()
    if emulator is None:
        pytest.skip('k1520emu nicht gefunden (../a5120emu oder $K1520_HOME)')
    python, haupt = emulator
    quelle = projekt / 'src' / 'pc_1715' / 'biop.mac'
    text, anzahl = re.subn(rb'(?im)^(monitor[ \t]+equ[ \t]+)0', rb'\g<1>1', quelle.read_bytes())
    assert anzahl == 1
    quelle.write_bytes(text)
    vorlage = (projekt / 'prebuilt' / 'pc_1715' / 'bootsec.bin').read_bytes()
    CPABuilder(str(projekt), log_callback=lambda _: None).build('diskimagehfe', bau_config('pc_1715'))
    build = projekt / 'build'
    assert (build / '@os.com').stat().st_size > 104 * 128
    assert (projekt / 'prebuilt' / 'pc_1715' / 'bootsec.bin').read_bytes() == vorlage
    pruefe_bootkopf(build)
    lauf = subprocess.run(
        [python, PROJEKT / 'tests' / 'emulator_lauf.py', os.path.dirname(os.path.dirname(os.path.dirname(haupt))),
         *MASCHINEN['pc_1715'], build / 'cpadisk.hfe', 'dir @os.com'],
        capture_output=True, text=True, cwd=projekt, timeout=110)
    assert lauf.returncode == 0, lauf.stderr[-3000:]
    assert '@OS' in json.loads(lauf.stdout)[1].upper().rsplit('>', 2)[-2].replace('DIR @OS.COM', '')


#: Variante → Maschine und Diskettenformat des Emulators
MASCHINEN = {'bc_a5120': ('a5120', 'cpa780'), 'bc_a5120_920615': ('a5120', 'cpa780'),
             'gide_a5120': ('a5120', 'cpa780'), 'pc_1715': ('pc1715', 'cpa800')}


@pytest.mark.boot
@je_variante(MASCHINEN)
def test_boot_und_ccp(gebaut, variante):
    """Vom Kaltstart bis zu Befehlen, die CCP und BDOS wirklich arbeiten lassen."""
    projekt, _ = gebaut(variante)
    from conftest import PROJEKT
    emulator = CPABuilder(str(PROJEKT), log_callback=lambda _: None).find_disktool_app()
    if emulator is None:
        pytest.skip('k1520emu nicht gefunden (../a5120emu oder $K1520_HOME)')
    python, haupt = emulator
    wurzel = os.path.dirname(os.path.dirname(os.path.dirname(haupt)))
    # Kopie: der Emulator schreibt auf die Diskette.
    kopie = projekt / 'boot.hfe'
    kopie.write_bytes((projekt / 'ergebnis' / 'cpadisk.hfe').read_bytes())
    lauf = subprocess.run(
        [python, PROJEKT / 'tests' / 'emulator_lauf.py', wurzel, *MASCHINEN[variante], kopie,
         'dir @os.com', 'save 1 neu.com', 'dir neu.*', 'ren alt.com=neu.com', 'dir alt.*',
         'era alt.com', 'dir alt.*', 'gibtsnicht', 'user 3', 'dir'],
        capture_output=True, text=True, cwd=projekt, timeout=110)
    assert lauf.returncode == 0, lauf.stderr[-3000:]
    schirme = json.loads(lauf.stdout)

    def antwort(nr):
        """Was seit der Eingabe von Befehl nr auf dem Bildschirm steht."""
        return schirme[nr].upper().rsplit('>', 2)[-2]
    print('\n'.join(z.rstrip() for z in schirme[-1].splitlines() if z.strip()))
    assert '@OS' in antwort(1).replace('DIR @OS.COM', '')
    assert 'NEU' in antwort(3).replace('DIR NEU.*', '')
    assert 'ALT' in antwort(5).replace('DIR ALT.*', '')
    assert 'ALT      COM' not in antwort(7) and 'ALT.COM' not in antwort(7)
    assert 'GIBTSNICHT?' in antwort(8).replace(' ', '')
