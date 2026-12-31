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
    groesse = 819200 if variante.endswith(('1715', 'k8915', 'prg710')) else 813824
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
@je_variante(['pc_1715', 'cpa_pc1715'])
def test_bootkopf_laedt_das_ganze_system(gebaut, variante):
    projekt, _ = gebaut(variante)
    pruefe_bootkopf(projekt / 'ergebnis')


beide_1715 = pytest.mark.parametrize('variante', ['pc_1715', 'cpa_pc1715'])


def starte_1715(projekt, variante, werte, *befehle, maschine='pc1715', ausbau=None, **umgebung):
    """Schalter in den Quellen ändern, bauen, starten; liefert die Bildschirme."""
    from conftest import PROJEKT
    emulator = CPABuilder(str(PROJEKT), log_callback=lambda _: None).find_disktool_app()
    if emulator is None:
        pytest.skip('k1520emu nicht gefunden (../a5120emu oder $K1520_HOME)')
    python, haupt = emulator
    quelle = projekt / 'src' / variante / ('biop.mac' if variante == 'pc_1715' else 'setup.mac')
    text = quelle.read_bytes()
    for name, wert in werte.items():
        text, anzahl = re.subn(rb'(?im)^(%s[ \t]+equ[ \t]+)\w+' % name.encode(), rb'\g<1>%d' % wert, text)
        assert anzahl == 1, name
    quelle.write_bytes(text)
    CPABuilder(str(projekt), log_callback=lambda _: None).build('diskimagehfe', bau_config(variante))
    lauf = subprocess.run(
        [python, PROJEKT / 'tests' / 'emulator_lauf.py', os.path.dirname(os.path.dirname(os.path.dirname(haupt))),
         maschine, 'cpa800', projekt / 'build' / 'cpadisk.hfe', *befehle],
        capture_output=True, text=True, cwd=projekt, timeout=110,
        env=dict(os.environ, CPA_EMU_AUSBAU=json.dumps(ausbau or {}), **umgebung))
    assert lauf.returncode == 0, lauf.stderr[-3000:]
    return json.loads(lauf.stdout)


@pytest.mark.boot
@beide_1715
def test_pc1715_startet_mit_mehr_als_104_saetzen(projekt, variante):
    """Mit Monitor ist @os.com länger, als die Vorlage des Bootkopfs vorsieht."""
    vorlage = (projekt / 'prebuilt' / 'pc_1715' / 'bootsec.bin').read_bytes()
    schirme = starte_1715(projekt, variante, {'monitor': 1}, 'dir @os.com')
    build = projekt / 'build'
    assert (build / '@os.com').stat().st_size > 104 * 128
    assert (projekt / 'prebuilt' / 'pc_1715' / 'bootsec.bin').read_bytes() == vorlage
    pruefe_bootkopf(build)
    assert '@OS' in schirme[1].upper().rsplit('>', 2)[-2].replace('DIR @OS.COM', '')


@pytest.mark.boot
@pytest.mark.parametrize('paritaet', [0, 1, 2])
@beide_1715
def test_pc1715_ram_floppy_raf(projekt, variante, paritaet):
    schirme = starte_1715(projekt, variante, {'raf': 1, 'rafpar': paritaet}, 'pip m:=pip.com', 'dir m:', 'm:pip b.com=pip.com',
                          'dir m:', ausbau={'raf': 'raf128'})
    assert re.search(r'M: PIP +COM', schirme[2].upper().rsplit('>', 2)[-2])
    # PIP von M: geladen und gelaufen: Lesen und Schreiben stimmen überein.
    assert 'PIP?' not in schirme[3].upper().rsplit('>', 2)[-2]


@pytest.mark.boot
@pytest.mark.parametrize('bab, babdyn, uhr, maschine', [
    (2, 0, 'ESC', 'pc1715-k7221'), (1, 0, 'ESC', 'pc1715'), (2, 10, 'WARTEN', 'pc1715-k7221')])
@beide_1715
def test_pc1715_wechselt_das_bildschirmformat(projekt, variante, bab, babdyn, uhr, maschine):
    """Die Diskette ist für den anderen Bildschirm eingestellt; nach dem Wechsel stehen die Zeilen richtig."""
    zeilen = 16 if maschine == 'pc1715-k7221' else 24
    schirm = starte_1715(projekt, variante, {'bab': bab, 'babdyn': babdyn}, 'dir @os.com', maschine=maschine,
                         CPA_EMU_UHR=uhr, CPA_EMU_ZEILEN=str(zeilen))[-1].splitlines()
    assert [z for z in schirm if z.strip()][-1].rstrip() == 'A>'
    assert any(z.startswith('A: @OS') for z in schirm)


@pytest.mark.boot
@pytest.mark.parametrize('warmstart', ['KOPIE', 'DISK', 'KALT'])
def test_cpa_a5120_startet_von_der_gide_platte(projekt, warmstart):
    """System mit SYSWRCPA auf die Platte schreiben, dann ohne Diskette mit dem Urlader UL4 starten."""
    from conftest import PROJEKT
    from cpa_kconfig_parser import parse_kconfig
    from kombinationen import _faktoren, als_config
    from test_kombinationen import gide_platte
    emulator = CPABuilder(str(PROJEKT), log_callback=lambda _: None).find_disktool_app()
    if emulator is None:
        pytest.skip('k1520emu nicht gefunden (../a5120emu oder $K1520_HOME)')
    python, haupt = emulator
    wurzel = os.path.dirname(os.path.dirname(os.path.dirname(haupt)))
    platte = gide_platte(wurzel, projekt / 'platte.img')
    if platte is None:
        pytest.skip('Plattenabbild des Emulators fehlt')
    werte = _faktoren(parse_kconfig(str(PROJEKT / 'config' / 'cpa_a5120' / 'Kconfig.system')), 'cpa_a5120')[1]
    for gruppe, wahl in (('ANZGIDE', '8'), ('DRIVE_B', '11580'), ('DRIVE_C', '0'), ('DRIVE_D', '0'),
                         ('RAMDISK', 'NONE'), ('WARMSTART', warmstart)):
        werte.update({n: 'y' if n == f'SYSTEM_{gruppe}_{wahl}' else None
                      for n in werte if n.startswith(f'SYSTEM_{gruppe}_')})
    werte.update(SYSTEM_RTCGUNX='y', SYSTEM_BCD_UHR=None, SYSTEM_DATUM=None)
    config = {**bau_config('cpa_a5120'), **als_config(werte)}
    builder = CPABuilder(str(projekt), log_callback=lambda _: None)
    CPABuilder.save_config(config, str(projekt / '.config'))
    builder.run_patch_mac(str(projekt / '.config'), 'cpa_a5120', 'patch')
    builder.build('diskimagehfe', config)
    assert (projekt / 'build' / 'k2526ul4.bin').is_file()
    ausbau = {'laderom': 'ul4', 'drive_types': ['K5601', 'K5601', 'none', 'none'],
              'gide': {'basis': 0xD0, 'rtc': True, 'abbild': platte}}

    def lauf(image, *befehle):
        ergebnis = subprocess.run([python, PROJEKT / 'tests' / 'emulator_lauf.py', wurzel, 'a5120', 'cpa780', image,
                                   *befehle], capture_output=True, text=True, cwd=projekt, timeout=110,
                                  env=dict(os.environ, CPA_EMU_AUSBAU=json.dumps(ausbau)))
        assert ergebnis.returncode == 0, ergebnis.stderr[-3000:]
        return json.loads(ergebnis.stdout)

    # PIP vergleicht mit [V] nach dem Schreiben.
    schirm = lauf(projekt / 'build' / 'cpadisk.hfe', 'pip c:=a:@os.com[v]', 'syswrcpa c:|S|@OS.COM|Y')
    assert 'fertig' in schirm[-1], schirm[-1]
    start, _, kopie, _, zwei = lauf('-', 'pip d:neu.com=c:pip.com[v]', 'dir d:neu.*', 'd:neu d:zwei.com=d:neu.com[v]', 'dir d:zwei.*')
    assert 'GIDE-Karte 0D0H: K1520EMU' in start and 'C: bis J:' in start and '0D5H ' in start, start
    assert re.search(r'D: NEU +COM', kopie), kopie
    assert re.search(r'D: ZWEI +COM', zwei), zwei


@pytest.mark.bau
def test_bootkopf_des_k8915(gebaut):
    """Kopf des ersten Sektors, wie ihn das Lade-ROM prüft, und dahinter vollständig @os.com."""
    projekt, _ = gebaut('cpa_k8915')
    boot = (projekt / 'ergebnis' / 'bootsec.bin').read_bytes()
    system = (projekt / 'ergebnis' / '@os.com').read_bytes()
    summe = 0xFFFF
    for byte in boot[:14]:
        summe ^= byte << 8
        for _ in range(8):
            summe = (summe << 1 ^ (0x1021 if summe & 0x8000 else 0)) & 0xFFFF
    assert boot[14:16] == summe.to_bytes(2, 'big')
    assert boot[0x20:0x22] == b'\0\0'                     # sonst sucht CP/A hier das Verzeichnis
    assert boot[16 + 26:][:len(system)] == system
    assert 16 + 26 + len(system) <= sum(boot[4:7]) * 1024


@pytest.mark.boot
@pytest.mark.parametrize('maschine', ['k8915', 'k8915-g2'])
def test_k8915_tastatur_raf_und_monitor(projekt, maschine):
    """Rücktaste, CAPS, Monitor (ALT1) und RAM-Floppy; Plätze der K7672-Matrix."""
    schirme = starte_1715(projekt, 'cpa_k8915', {'monitor': 1, 'raf': 1}, 'pip m:=pip.com', 'dir m:',
                          '|d|x|0x67|i|0x26|r| M:', maschine=maschine, ausbau={'raf': 'raf128'})
    assert re.search(r'M: PIP +COM', schirme[2].upper().rsplit('>', 2)[-2])
    # Bei CAPS ergibt die Taste R ein großes, Umschalt+M ein kleines Zeichen.
    assert re.search(r'A>diR m:.*\nM: PIP +COM', schirme[3]), schirme[3]


@pytest.mark.bau
def test_bootsektor_des_prg710(gebaut):
    """Kennung und Lader, wie sie das Lade-ROM erwartet, und dahinter vollständig @os.com."""
    projekt, _ = gebaut('cpa_prg710')
    system = (projekt / 'ergebnis' / '@os.com').read_bytes()
    for name in ('bootsec.bin', 'cpadisk.img'):
        boot = (projekt / 'ergebnis' / name).read_bytes()[:20480]
        assert boot[:5] == b'\x18\x03SYL'
        assert boot[0x20:0x22] == b'\0\0'                 # sonst sucht CP/A hier das Verzeichnis
        assert boot[0x80:][:len(system)] == system


@pytest.mark.boot
def test_prg710_1_tastatur_raf_und_monitor(projekt):
    schirme = starte_1715(projekt, 'cpa_prg710', {'monitor': 1, 'raf': 1}, 'pip m:=pip.com', 'dir m:',
                          '|d|x|0x67|i|0x26|r| M:', maschine='prg710-1', ausbau={'raf': 'raf128'})
    assert re.search(r'M: PIP +COM', schirme[2].upper().rsplit('>', 2)[-2])
    assert re.search(r'A>diR m:.*\nM: PIP +COM', schirme[3]), schirme[3]


@pytest.mark.boot
def test_prg710_tastatur_raf_und_monitor(projekt):
    """K7609: Rücktaste (08H), CASE (68H), Strg (28H) als Codes des Tastaturcontrollers."""
    schirme = starte_1715(projekt, 'cpa_prg710', {'tast': 9, 'monitor': 1, 'raf': 1}, 'pip m:=pip.com', 'dir m:',
                          '|d|x|0x08|i|0x68|r|0x68| m:', 'xyz|0x28|x|dir m:', maschine='prg710', ausbau={'raf': 'raf128'})
    assert re.search(r'M: PIP +COM', schirme[2].upper().rsplit('>', 2)[-2])
    assert re.search(r'A>diR m:.*\nM: PIP +COM', schirme[3]), schirme[3]
    assert re.search(r'M: PIP +COM', schirme[4].upper().rsplit('>', 2)[-2])


@pytest.mark.boot
@pytest.mark.parametrize('maschine, tast', [('prg710-1', 72), ('prg710', 9)])
def test_prg710_neustart_ohne_diskette(projekt, maschine, tast):
    """Findet der Neustart kein System, meldet sich das Lade-ROM; mit Diskette startet ENTER bzw. ET wieder."""
    schirm = starte_1715(projekt, 'cpa_prg710', {'tast': tast, 'wbootv': 1},
                         'pip|DISKETTE RAUS||DISKETTE REIN||', 'dir @os.com', maschine=maschine)[-1]
    assert 'A: @OS' in schirm.upper(), schirm


#: Variante → Maschine und Diskettenformat des Emulators
MASCHINEN = {'bc_a5120': ('a5120', 'cpa780'), 'bc_a5120_920615': ('a5120', 'cpa780'),
             'gide_a5120': ('a5120', 'cpa780'), 'cpa_a5120': ('a5120', 'cpa780'), 'pc_1715': ('pc1715', 'cpa800'),
             'cpa_pc1715': ('pc1715', 'cpa800'), 'cpa_k8915': ('k8915', 'cpa800'),
             'cpa_prg710': ('prg710-1', 'cpa800')}


@pytest.mark.boot
@pytest.mark.parametrize('variante, maschine', [*((v, m) for v, (m, _) in MASCHINEN.items()),
                                                ('cpa_k8915', 'k8915-g2')])
def test_boot_und_ccp(gebaut, variante, maschine):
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
        [python, PROJEKT / 'tests' / 'emulator_lauf.py', wurzel, maschine, MASCHINEN[variante][1], kopie,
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
