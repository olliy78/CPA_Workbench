"""Installer: Update ohne Verlust eigener Arbeit, Riegel vor dem Löschen, Paketinhalt."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import bestand
import paket_bauen
import pytest
from conftest import PROJEKT

PAKETE = PROJEKT / 'packaging'
nur_linux = pytest.mark.skipif(not sys.platform.startswith('linux'), reason='Linux-Installer')


# ── bestand.py: Update und Deinstallation ───────────────────────────────────

def lege_an(ordner, dateien):
    for name, text in dateien.items():
        (ordner / name).parent.mkdir(parents=True, exist_ok=True)
        (ordner / name).write_text(text)


def paket(ordner, dateien):
    lege_an(ordner, dateien)
    (ordner / bestand.BESTAND).write_text(
        json.dumps({n: bestand.summe(ordner / n) for n in dateien}))
    return ordner


ALT = {'src/gleich.mac': '1', 'src/ich.mac': '1', 'src/neu.mac': '1', 'src/beide.mac': '1',
       'src/weg.mac': '1', 'alt/nur.txt': '1', 'app/x.py': '1'}
NEU = {'src/gleich.mac': '1', 'src/ich.mac': '1', 'src/neu.mac': '2', 'src/beide.mac': '2',
       'src/dazu.mac': '2', 'app/x.py': '2'}


@pytest.fixture
def installiert(tmp_path):
    wurzel = tmp_path / 'inst'
    bestand.kopieren(paket(tmp_path / 'alt', ALT), wurzel)
    lege_an(wurzel, {'src/ich.mac': 'meins', 'src/beide.mac': 'meins', 'src/eigen.mac': 'meins',
                     '.config': 'CONFIG', 'build/@os.com': 'x'})
    return wurzel


def inhalt(wurzel):
    return {p.relative_to(wurzel).as_posix(): p.read_text() for p in wurzel.rglob('*')
            if p.is_file() and p.name != bestand.BESTAND}


def test_update_behaelt_eigene_aenderungen(installiert, tmp_path):
    bestand.sichern(installiert)
    bestand.kopieren(paket(tmp_path / 'neu', NEU), installiert)
    assert bestand.zusammenfuehren(installiert) == ['src/beide.mac']
    ist = inhalt(installiert)
    ablage = [n for n in ist if n.startswith(bestand.EIGENES)]
    assert len(ablage) == 1 and ablage[0].endswith('src/beide.mac') and ist.pop(ablage[0]) == 'meins'
    assert ist == {'src/gleich.mac': '1', 'src/ich.mac': 'meins', 'src/neu.mac': '2',
                   'src/beide.mac': '2', 'src/dazu.mac': '2', 'src/eigen.mac': 'meins',
                   'app/x.py': '2', '.config': 'CONFIG', 'build/@os.com': 'x'}
    assert not (installiert / 'alt').exists()


def test_abgebrochenes_update_stellt_den_alten_stand_her(installiert, tmp_path):
    vorher = inhalt(installiert)
    bestand.sichern(installiert)
    bestand.kopieren(paket(tmp_path / 'neu', NEU), installiert)
    bestand.zurueck(installiert)
    assert inhalt(installiert) == vorher
    # Abbruch ohne Aufräumen (Strom weg): der nächste Lauf findet den alten Stand.
    bestand.sichern(installiert)
    bestand.kopieren(tmp_path / 'neu', installiert)
    bestand.sichern(installiert)
    bestand.zurueck(installiert)
    assert inhalt(installiert) == vorher


def test_update_von_einer_version_ohne_bestand(installiert, tmp_path):
    (installiert / bestand.BESTAND).unlink()
    bestand.sichern(installiert)
    bestand.kopieren(paket(tmp_path / 'neu', NEU), installiert)
    # Was geändert ist, lässt sich nicht feststellen: alles Abweichende unter src/ aufheben.
    assert bestand.zusammenfuehren(installiert) == [
        'src/beide.mac', 'src/ich.mac', 'src/neu.mac']
    assert inhalt(installiert)['src/eigen.mac'] == 'meins'


def test_deinstallieren_laesst_eigenes_stehen(installiert):
    bestand.entfernen(installiert)
    assert set(inhalt(installiert)) == {'src/ich.mac', 'src/beide.mac', 'src/eigen.mac'}


def test_deinstallieren_folgt_keinem_pfad_nach_draussen(tmp_path):
    lege_an(tmp_path, {'fremd.txt': 'x', 'inst/a.txt': 'x'})
    summe = bestand.summe(tmp_path / 'fremd.txt')
    (tmp_path / 'inst' / bestand.BESTAND).write_text(
        json.dumps({'a.txt': summe, '../fremd.txt': summe, str(tmp_path / 'fremd.txt'): summe}))
    bestand.entfernen(tmp_path / 'inst')
    assert (tmp_path / 'fremd.txt').exists() and not (tmp_path / 'inst' / 'a.txt').exists()


def test_deinstallieren_verlangt_den_ausweis(tmp_path):
    lege_an(tmp_path, {'wichtig.txt': 'x'})
    with pytest.raises(SystemExit):
        bestand.entfernen(tmp_path)
    assert (tmp_path / 'wichtig.txt').exists()


def test_windows_rettet_geaenderte_dateien_vor_dem_loeschen(installiert):
    bestand.retten(installiert)
    gerettet = {n.split('/', 2)[2] for n in inhalt(installiert) if n.startswith(bestand.EIGENES)}
    assert gerettet == {'src/ich.mac', 'src/beide.mac', 'src/eigen.mac'}


# ── Paketinhalt ─────────────────────────────────────────────────────────────

@pytest.fixture(scope='module')
def linux_paket(tmp_path_factory):
    """Ausgepacktes Paket; statt der echten Wheels ein leerer Ordner (kein Netz)."""
    ordner = tmp_path_factory.mktemp('paket')
    (ordner / 'wheels').mkdir()
    archiv = paket_bauen.baue_linux(ordner, ordner / 'wheels')
    ziel = ordner / 'aus'
    shutil.unpack_archive(archiv, ziel, filter='tar')
    return next(ziel.iterdir())


@pytest.mark.parametrize('system, dabei, fehlt', [
    ('linux', {'tools/cparun', 'tools/k1520disktool'}, {'tools/cparun.exe'}),
    ('windows', {'tools/cparun.exe', 'tools/k1520disktool.exe'}, {'tools/cparun'}),
])
def test_paket_enthaelt_was_ein_bau_braucht(system, dabei, fehlt):
    dateien = set(paket_bauen.paketdateien(system))
    dabei |= {'cpa_workbench.py', 'VERSION', 'LICENSE', 'README.md', 'app/main.py',
              'app/icons/power.svg', 'app/rauchtest.py', 'tools/m80.com', 'tools/formats.yaml',
              'tools/gw_suche.py', 'src/bc_a5120/bios.mac', 'cpaFormates.cfg',
              'tools/rekonstruktion/src/ccp89.mac', 'config/Kconfig.build', 'doc/cpa_doc.txt'}
    assert dabei <= dateien and not fehlt & dateien
    assert not [d for d in dateien if d.startswith(('tests/', 'packaging/', '.', 'dist/', 'build/'))]


@nur_linux
def test_ausgepacktes_paket(linux_paket):
    for name in ('install.sh', 'uninstall.sh', 'payload/tools/cparun'):
        assert os.access(linux_paket / name, os.X_OK), name
    for name, summe in bestand.lies_bestand(linux_paket / 'payload').items():
        assert bestand.summe(linux_paket / 'payload' / name) == summe


def test_beigelegte_programme_brauchen_keine_fremden_bibliotheken():
    """cparun.exe brauchte bis 0.3 MSVCP140.dll, die auf einem frischen Windows fehlt."""
    exe = (PROJEKT / 'tools' / 'cparun.exe').read_bytes().lower()
    assert b'msvcp140' not in exe and b'vcruntime' not in exe and b'libstdc++' not in exe
    assert b'libstdc++.so' not in (PROJEKT / 'tools' / 'cparun').read_bytes()


def test_alles_nachgeladene_hat_eine_pruefsumme():
    pins = paket_bauen.PINS
    for eintrag in (pins['python']['linux'], pins['python']['windows'], *pins['quellen'].values()):
        assert re.fullmatch('[0-9a-f]{64}', eintrag['sha256'])
    lock = (PAKETE / 'requirements.lock').read_text()
    for block in re.split(r'\n(?=\S)', lock):
        if '==' in block:
            assert '--hash=sha256:' in block, block[:60]
    for name in ('pyside6-essentials==', 'bitarray==', 'pyserial==', 'requests=='):
        assert name in lock


# ── Skripte ─────────────────────────────────────────────────────────────────

@nur_linux
def test_shell_loescht_nie_mit_leerer_variable():
    for name in ('install.sh', 'uninstall.sh'):
        for zeile in (PAKETE / name).read_text().splitlines():
            for befehl in re.findall(r'rm -rf ([^;]*)', zeile):
                assert all(':?}' in ziel for ziel in befehl.split('#')[0].split()), zeile


def lauf(skript, *args, heim, **umgebung):
    return subprocess.run(['sh', skript, *map(str, args)], capture_output=True, text=True,
                          stdin=subprocess.DEVNULL,
                          env={**os.environ, 'HOME': str(heim), 'XDG_DATA_HOME': '', **umgebung})


@nur_linux
def test_installer_verweigert_fremde_ordner(linux_paket, tmp_path):
    fremd = tmp_path / 'Dokumente'
    lege_an(fremd, {'brief.txt': 'x'})
    for ziel in (tmp_path, fremd):
        r = lauf(linux_paket / 'install.sh', '--prefix', ziel, heim=tmp_path)
        assert r.returncode == 1 and 'Fehler' in r.stderr
    assert (fremd / 'brief.txt').exists()


@nur_linux
def test_installer_fuehrt_kein_unbekanntes_python_aus(linux_paket, tmp_path):
    falsch = tmp_path / 'python.tar.gz'
    falsch.write_bytes(b'anderes')
    r = lauf(linux_paket / 'install.sh', '--prefix', tmp_path / 'ziel', heim=tmp_path,
             CPA_PYTHON_ARCHIV=str(falsch))
    assert r.returncode == 1 and 'Prüfsumme' in r.stderr
    assert not (tmp_path / 'ziel' / 'python').exists()


@nur_linux
def test_hilfe_und_unbekannte_option(linux_paket, tmp_path):
    r = lauf(linux_paket / 'install.sh', '--help', heim=tmp_path)
    assert r.returncode == 0 and '--prefix' in r.stdout
    assert lauf(linux_paket / 'install.sh', '--quatsch', heim=tmp_path).returncode == 1
    assert list(tmp_path.iterdir()) == []


@nur_linux
def test_uninstall_ausserhalb_einer_installation(tmp_path):
    lege_an(tmp_path, {'x/wichtig.txt': 'x', 'x/bin/a': ''})
    shutil.copy(PAKETE / 'uninstall.sh', tmp_path / 'x' / 'bin')
    r = lauf(tmp_path / 'x' / 'bin' / 'uninstall.sh', '-y', '--purge', heim=tmp_path)
    assert r.returncode == 1 and (tmp_path / 'x' / 'wichtig.txt').exists()


@nur_linux
def test_starter_der_arbeitskopie(projekt):
    r = subprocess.run(['bash', projekt / 'run_workbench.sh'], capture_output=True, text=True)
    assert r.returncode == 1 and 'pip install -r requirements.txt' in r.stdout


def test_batchdateien_sind_ascii_mit_crlf():
    for pfad in (PROJEKT / 'run_workbench.bat', PAKETE / 'build_installer.bat'):
        roh = pfad.read_bytes()
        roh.decode('ascii')
        assert roh.count(b'\n') == roh.count(b'\r\n') > 0, pfad


def test_iss_holt_frueh_gebrauchte_dateien_mit_dontcopy():
    """In PrepareToInstall ist noch nichts kopiert; ohne dontcopy scheitert erst der Anwender."""
    iss = (PAKETE / 'cpa_workbench.iss').read_text(encoding='utf-8-sig')
    frueh = re.findall(r"ExtractTemporaryFiles?\('([^']+)'\)", iss)
    ohne_kopie = re.findall(r'Source: "[^"]*\\([^"\\]+)"; Flags: dontcopy', iss)
    assert frueh and set(frueh) == set(ohne_kopie)
    assert 'AppId={{A1C2332F-8688-4D5F-9E72-7461DD9937F4}' in iss     # sonst kein Update mehr


# ── Die ganze Installation ──────────────────────────────────────────────────

@nur_linux
@pytest.mark.installer
def test_installation_update_fehlschlag_deinstallation(tmp_path):
    dist = Path(os.environ.get('CPA_DIST', tmp_path / 'dist'))
    subprocess.run([sys.executable, PAKETE / 'paket_bauen.py', 'linux', '--dist', dist], check=True)
    quelle = dist / f'cpa-workbench-{paket_bauen.VERSION}-linux-x86_64'
    heim = tmp_path / 'mein heim'                       # mit Leerzeichen
    heim.mkdir()
    wurzel = heim / 'CPA_Workbench'

    r = lauf(quelle / 'install.sh', '-y', heim=heim)
    assert r.returncode == 0, r.stdout + r.stderr
    assert 'Testbau: 813824' in r.stdout and 'Oberfläche' in r.stdout
    starter = heim / '.local/bin/cpa-workbench'
    assert starter.resolve() == wurzel / 'bin/cpa-workbench'
    assert f'Exec="{wurzel}/bin/cpa-workbench"' in (
        heim / '.local/share/applications/cpa-workbench.desktop').read_text()
    gw = subprocess.run([wurzel / 'python/bin/gw', '--help'], capture_output=True, text=True)
    assert 'usage' in (gw.stdout + gw.stderr).lower()

    lege_an(wurzel, {'src/eigen.mac': 'meins'})
    kaputt = shutil.copytree(quelle, tmp_path / 'kaputt')
    (kaputt / 'payload/app/rauchtest.py').write_text('raise SystemExit("absichtlich")')
    r = lauf(kaputt / 'install.sh', '-y', heim=heim)
    assert r.returncode == 1 and 'vorherige Fassung' in r.stdout
    assert 'Testbau' in (wurzel / 'app/rauchtest.py').read_text()
    assert not (wurzel / 'python.alt').exists() and not (wurzel / '.update-alt').exists()

    r = lauf(wurzel / 'bin/uninstall.sh', '-y', heim=heim)
    assert r.returncode == 0, r.stderr
    assert [p for p in wurzel.rglob('*') if p.is_file()] == [wurzel / 'src/eigen.mac']
    assert not starter.is_symlink()
