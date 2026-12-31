"""Build-Engine ohne echten Bau: Auswahl, Suche nach Werkzeugen, Schreibwege, Fehlertexte."""

import os
import subprocess
import sys
from types import SimpleNamespace

import gw_suche
import pytest
from conftest import PROJEKT, VARIANTEN, bau_config
from cpa_builder import CPABuilder


@pytest.fixture
def zeilen():
    return []


@pytest.fixture
def builder(projekt, zeilen, monkeypatch, tmp_path):
    monkeypatch.delenv('K1520_HOME', raising=False)
    monkeypatch.setenv('HOME', str(tmp_path / 'heim'))
    return CPABuilder(str(projekt), log_callback=zeilen.append)


def skript(pfad, text):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(f'#!{sys.executable}\n{text}')
    pfad.chmod(0o755)
    return pfad


def test_varianten_und_hauptquellen(builder):
    assert [v for v, _ in builder.get_available_variants()] == VARIANTEN
    assert {v: builder.detect_main_source(v) for v in VARIANTEN} == {
        'bc_a5120': 'bios', 'gide_a5120': 'bios', 'pc_1715': 'biop', 'bc_a5120_920615': 'biop',
        'cpa_a5120': 'bios', 'cpa_pc1715': 'bios', 'cpa_k8915': 'bios', 'cpa_prg710': 'bios'}
    assert builder.get_variant({'CONFIG_VARIANT_pc_1715': 'y', 'CONFIG_VARIANT_x': None}) == 'pc_1715'


def test_ohne_variante_wird_nicht_gebaut(builder):
    with pytest.raises(RuntimeError, match='Systemvariante'):
        builder.build('os', {})


def test_unpassender_diskettentyp_bricht_vor_dem_bau_ab(builder, projekt):
    with pytest.raises(RuntimeError, match='800K'):
        builder.build('diskimage', {'CONFIG_VARIANT_pc_1715': 'y', 'CONFIG_BUILD_DISKTYPE_780K': 'y'})
    assert not (projekt / 'build' / '@os.com').exists()


@pytest.mark.parametrize('ausgabe, meldung', [
    ('No Fatal error(s)', None),
    ('U 0003\n1 Fatal error(s)', 'M80 meldet Fehler in x.mac'),
    ('', 'M80 meldet Fehler'),
    ('%No END statement\nNo Fatal error(s)', 'CRLF'),
])
def test_m80_ausgabe_wird_geprueft(ausgabe, meldung):
    if meldung is None:
        CPABuilder._pruefe_m80(SimpleNamespace(stdout=ausgabe), 'x.mac')
    else:
        with pytest.raises(RuntimeError, match=meldung):
            CPABuilder._pruefe_m80(SimpleNamespace(stdout=ausgabe), 'x.mac')


def test_git_liefert_alle_quellen_mit_crlf():
    """Auch BIOP.MAC: ein frischer Klon hatte dort LF, M80 las darin keine Zeile."""
    if not (PROJEKT / '.git').exists():
        pytest.skip('keine Git-Arbeitskopie')
    dateien = [d for d in subprocess.run(['git', 'ls-files', '-z'], cwd=PROJEKT, check=True,
                                         capture_output=True, text=True).stdout.split('\0')
               if d.lower().endswith('.mac')]
    felder = subprocess.run(['git', 'check-attr', '-z', '--stdin', 'eol'], cwd=PROJEKT, check=True,
                            input='\0'.join(dateien), capture_output=True, text=True).stdout.split('\0')
    assert len(dateien) > 100
    assert not [d for d, wert in zip(felder[::3], felder[2::3]) if wert != 'crlf']


def test_gemeinsame_quellen_sind_keine_variante(builder):
    namen = [n for n, _ in builder.get_available_variants()]
    assert 'cpa_a5120' in namen and '_cpa' not in namen


def test_gleicher_name_in_zwei_ordnern_der_gemeinsamen_quellen(builder, projekt):
    """In build/ liegen alle Dateien in einem Ordner, eine würde die andere überschreiben."""
    (projekt / 'src' / '_cpa' / 'floppy' / 'bioscrt.mac').write_text('x')
    with pytest.raises(RuntimeError, match='bioscrt.mac gibt es zweimal'):
        builder.build('os', {'CONFIG_VARIANT_cpa_a5120': 'y'})


def test_ladeadresse_aus_der_ausgabe():
    assert CPABuilder._extract_p_value('* linkmt @os=cpabas,ccp,bdos,x:bios/p:0BA80') == '0BA80'
    assert not CPABuilder._extract_p_value('nichts')


def test_clean_leert_nur_build(builder, projekt):
    (projekt / 'build').mkdir()
    (projekt / 'build' / 'rest.erl').write_text('x')
    builder.clean()
    assert not (projekt / 'build' / 'rest.erl').exists()
    assert (projekt / 'src').is_dir()


# ── Greaseweazle: finden, nie nachladen ─────────────────────────────────────

def test_gw_neben_dem_laufenden_python_hat_vorrang(tmp_path, monkeypatch):
    exe = 'gw.exe' if os.name == 'nt' else 'gw'
    python = tmp_path / 'python' / 'bin'
    monkeypatch.setattr(sys, 'executable', str(python / 'python3'))
    monkeypatch.setattr(gw_suche.shutil, 'which', lambda _: '/irgendwo/gw')
    assert gw_suche.finde_gw(str(tmp_path)) == '/irgendwo/gw'
    windows = skript(python / 'Scripts' / exe, '')
    assert gw_suche.finde_gw(str(tmp_path)) == str(windows)
    eigenes = skript(python / exe, '')
    assert gw_suche.finde_gw(str(tmp_path)) == str(eigenes)


def test_ohne_gw_kommt_eine_erklaerung(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'executable', str(tmp_path / 'python3'))
    monkeypatch.setattr(gw_suche.shutil, 'which', lambda _: None)
    with pytest.raises(RuntimeError, match='Installer'):
        gw_suche.finde_gw(str(tmp_path))


# ── k1520emu finden ─────────────────────────────────────────────────────────

def ersatz_emulator(wurzel, disktool='', kennt_write_image=True):
    unter = 'Scripts/python.exe' if os.name == 'nt' else 'bin/python3'
    python = wurzel / 'venv' / unter
    python.parent.mkdir(parents=True)
    python.symlink_to(sys.executable)
    haupt = wurzel / 'app' / 'disktool' / 'main.py'
    haupt.parent.mkdir(parents=True)
    haupt.write_text(disktool)
    (haupt.parent / 'physical_cli.py').write_text('"write-image"' if kennt_write_image else '')
    return [str(python), str(haupt)]


def test_emulator_im_nachbarordner(builder, projekt):
    assert builder.find_disktool_app() is None and builder._find_physical_disktool() is None
    befehl = ersatz_emulator(projekt.parent / 'a5120emu')
    assert builder.find_disktool_app() == befehl == builder._find_physical_disktool()


def test_alter_emulator_startet_aber_schreibt_nicht(builder, projekt, zeilen):
    befehl = ersatz_emulator(projekt.parent / 'a5120emu', kennt_write_image=False)
    assert builder.find_disktool_app() == befehl
    assert builder._find_physical_disktool() is None
    assert any('write-image' in z for z in zeilen)


def test_falsches_k1520_home_faellt_auf(builder, projekt, monkeypatch, tmp_path):
    ersatz_emulator(projekt.parent / 'a5120emu')
    monkeypatch.setenv('K1520_HOME', str(tmp_path / 'tippfehler'))
    with pytest.raises(RuntimeError, match='K1520_HOME'):
        builder._find_physical_disktool()


# ── Diskette schreiben (mit Ersatzprogrammen statt Laufwerk) ────────────────

@pytest.fixture
def image(projekt):
    (projekt / 'build').mkdir(exist_ok=True)
    (projekt / 'build' / 'cpadisk.img').write_bytes(b'x')


MELDE = 'import json,sys\ndef m(**k): print(json.dumps(k), flush=True)\n'


def test_schreiben_mit_dem_disktool(builder, projekt, image, zeilen):
    ersatz_emulator(projekt.parent / 'a5120emu', MELDE + '''
print(' '.join(sys.argv[1:]))
for i in range(161): m(art='fortschritt', anteil=i/160, text=f'Spur {i}')
m(art='fertig')''')
    builder.write_image(bau_config('bc_a5120'))
    text = '\n'.join(zeilen)
    assert '--fs cpa_ds80_5x1024_boot write-image' in text
    assert '100 %' in text and text.count(' % - Spur') <= 12


@pytest.mark.parametrize('programm, meldung', [
    (MELDE + "m(art='fehler', text='Spur 3 schadhaft'); sys.exit(1)", 'Spur 3 schadhaft'),
    ('import sys; sys.exit(7)', 'endete mit 7'),
    ('pass', 'nicht geschrieben'),
], ids=['schadstelle', 'absturz', 'ohne-fertig'])
def test_misslungenes_schreiben_ist_ein_fehler(builder, projekt, image, programm, meldung):
    ersatz_emulator(projekt.parent / 'a5120emu', programm)
    with pytest.raises(RuntimeError, match=meldung):
        builder.write_image(bau_config('bc_a5120'))


@pytest.mark.skipif(os.name == 'nt', reason='Ersatzprogramm ist ein Unix-Skript')
@pytest.mark.parametrize('variante, format_', [('bc_a5120', 'cpa780'), ('pc_1715', 'cpa800')])
def test_ohne_emulator_schreibt_gw(builder, tmp_path, image, zeilen, variante, format_):
    builder.gw_cmd = str(skript(tmp_path / 'gw', 'import sys; print("GW", *sys.argv[1:])'))
    builder.write_image(bau_config(variante))
    aufruf = next(z for z in zeilen if 'GW write' in z)
    assert f'--format={format_}' in aufruf


@pytest.mark.skipif(os.name == 'nt', reason='Ersatzprogramm ist ein Unix-Skript')
def test_fehler_von_gw_kommt_an(builder, tmp_path, image):
    builder.gw_cmd = str(skript(tmp_path / 'gw', 'import sys; print("No device"); sys.exit(1)'))
    with pytest.raises(RuntimeError):
        builder.write_image(bau_config('bc_a5120'))
