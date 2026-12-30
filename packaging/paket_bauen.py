#!/usr/bin/env python3
# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Installationspakete bauen.

    packaging/paket_bauen.py linux       dist/cpa-workbench-<version>-linux-x86_64.tar.gz
    packaging/paket_bauen.py windows     dist/cpa-workbench-<version>-win-x64-setup.exe

Das Windows-Paket braucht Inno Setup ab 6.5 (ISCC.exe), unter Linux über wine.  Gesucht wird
in $ISCC, im PATH und in den üblichen Ordnern.  Mit --ohne-setup entsteht nur der Ordner, aus
dem Inno das Setup schnürt.
"""

import argparse
import fnmatch
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import venv
from pathlib import Path

HIER = Path(__file__).resolve().parent
PROJEKT = HIER.parent
sys.path.insert(0, str(HIER))
from bestand import BESTAND, summe                                              # noqa: E402

PINS = json.loads((HIER / 'pins.json').read_text(encoding='utf-8'))
VERSION = (PROJEKT / 'VERSION').read_text().strip()

#: Nicht ins Paket: Entwicklung und Tests.
AUSSEN_VOR = ['.*', 'pytest.ini', 'packaging/*', 'installer/*', 'tests/*', 'run_*', 'requirements*.txt',
              'tools/16bitTest/*', 'tools/test_patch_mac.py', 'build/*', 'dist/*']
NUR_LINUX = ['tools/cparun', 'tools/k1520disktool', 'tools/cpmcp', 'tools/cpmls',
             'tools/extract_files']


def lade(url, sha256, ziel):
    urllib.request.urlretrieve(url, ziel)
    if summe(ziel) != sha256:
        ziel.unlink()
        sys.exit(f'Prüfsumme stimmt nicht: {url}')


def baue_wheels(ziel):
    """Greaseweazle und crcmod als plattformunabhängige Wheels bauen.

    Beide haben eine C-Erweiterung, die beim Anwender einen Übersetzer bräuchte, und beide
    laufen ohne sie (nur langsamer; gegenüber der Laufwerkszeit unerheblich).  Sie wird
    weggelassen, indem setup() abgefangen wird, statt fremde setup.py zu ändern.
    """
    ziel.mkdir(parents=True, exist_ok=True)
    fehlend = {n: q for n, q in PINS['quellen'].items()
               if not list(ziel.glob(f'{n}-{q["version"]}-py3-none-any.whl'))}
    if not fehlend:
        return
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        venv.create(tmp / 'venv', with_pip=True)
        python = tmp / 'venv' / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
        subprocess.run([python, '-m', 'pip', 'install', '-q', '--disable-pip-version-check',
                        'setuptools', 'setuptools_scm', 'wheel'], check=True)
        for name, quelle in fehlend.items():
            archiv = tmp / quelle['url'].rsplit('/', 1)[1]
            lade(quelle['url'], quelle['sha256'], archiv)
            shutil.unpack_archive(archiv, tmp / name)
            baum = next((tmp / name).iterdir())
            setup = baum / 'setup.py'
            setup.write_text(
                'import setuptools, distutils.core\n'
                '_setup = distutils.core.setup\n'
                'def _ohne_c(**kw):\n'
                '    kw.pop("ext_modules", None)\n'
                '    return _setup(**kw)\n'
                'distutils.core.setup = _ohne_c      # auch setuptools.setup endet hier\n'
                + setup.read_text(encoding='utf-8'), encoding='utf-8')
            subprocess.run([python, '-m', 'pip', 'wheel', '-q', '--no-deps', '--no-build-isolation',
                            '--disable-pip-version-check', '-w', ziel, baum], check=True,
                           env=dict(os.environ, SETUPTOOLS_SCM_PRETEND_VERSION=quelle['version']))


def paketdateien(system):
    """Dateien des Arbeitsbaums, die ins Paket gehören (was git ignoriert, bleibt draußen)."""
    liste = subprocess.run(['git', 'ls-files', '-co', '--exclude-standard', '-z'], cwd=PROJEKT,
                           check=True, capture_output=True, text=True, encoding='utf-8').stdout
    for name in sorted(set(filter(None, liste.split('\0')))):
        if any(fnmatch.fnmatch(name, m) for m in AUSSEN_VOR) or not (PROJEKT / name).is_file():
            continue
        if system == 'linux' and name.endswith('.exe') or system == 'windows' and name in NUR_LINUX:
            continue
        yield name


def baue_payload(system, ziel):
    bestand = {}
    for name in paketdateien(system):
        (ziel / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJEKT / name, ziel / name)
        bestand[name] = summe(ziel / name)
    # Der Bestandshelfer reist mit: die Deinstallation braucht ihn.
    shutil.copy2(HIER / 'bestand.py', ziel / 'app' / 'bestand.py')
    bestand['app/bestand.py'] = summe(ziel / 'app' / 'bestand.py')
    (ziel / BESTAND).write_text(json.dumps(bestand, indent=0), encoding='utf-8')
    geaendert = subprocess.run(['git', 'status', '--porcelain', 'src', 'additions', 'config'],
                               cwd=PROJEKT, capture_output=True, text=True).stdout
    if geaendert:
        print('WARNUNG: nicht eingecheckte Änderungen kommen mit ins Paket:\n' + geaendert)


def python_url(system):
    p = PINS['python']
    return ('https://github.com/astral-sh/python-build-standalone/releases/download/'
            f'{p["release"]}/cpython-{p["version"]}+{p["release"]}-{p[system]["ziel"]}'
            '-install_only_stripped.tar.gz')


def baue_linux(dist, wheels):
    name = f'cpa-workbench-{VERSION}-linux-x86_64'
    ordner = dist / name
    shutil.rmtree(ordner, ignore_errors=True)
    baue_payload('linux', ordner / 'payload')
    shutil.copytree(wheels, ordner / 'wheels')
    for datei in ('install.sh', 'uninstall.sh', 'cpa-workbench.desktop.in', 'requirements.lock'):
        shutil.copy2(HIER / datei, ordner / datei)
    shutil.copy2(PROJEKT / 'LICENSE', ordner)
    (ordner / 'python.pin').write_text(
        f'PY_URL="{python_url("linux")}"\nPY_SHA256="{PINS["python"]["linux"]["sha256"]}"\n')
    ziel = dist / f'{name}.tar.gz'
    with tarfile.open(ziel, 'w:gz') as tar:
        tar.add(ordner, name)
    return ziel


def finde_iscc():
    kandidaten = [os.environ.get('ISCC'), shutil.which('iscc')]
    for basis in (os.environ.get('LOCALAPPDATA', '') + '/Programs', 'C:/Program Files (x86)',
                  'C:/Program Files',
                  os.environ.get('WINEPREFIX', str(Path.home() / '.wine'))
                  + '/drive_c/Program Files (x86)'):
        kandidaten.append(basis + '/Inno Setup 6/ISCC.exe')
    iscc = next((k for k in kandidaten if k and Path(k).is_file()), None)
    if iscc is None:
        sys.exit('ISCC.exe nicht gefunden: Inno Setup ab 6.5 installieren '
                 '(winget install JRSoftware.InnoSetup) oder $ISCC setzen')
    return iscc


def baue_windows(dist, wheels, setup=True):
    ordner = dist / f'cpa-workbench-{VERSION}-windows'
    shutil.rmtree(ordner, ignore_errors=True)
    baue_payload('windows', ordner / 'payload')
    shutil.copytree(wheels, ordner / 'wheels')
    shutil.copy2(HIER / 'requirements.lock', ordner)
    if not setup:
        return ordner
    p = PINS['python']
    argumente = {'Version': VERSION, 'Paket': str(ordner), 'PySha256': p['windows']['sha256'],
                 'PyVersion': p['version'], 'PyRelease': p['release'], 'Ausgabe': str(dist)}
    befehl = [finde_iscc()]
    if os.name != 'nt':
        befehl.insert(0, 'wine')
        for k in ('Paket', 'Ausgabe'):
            argumente[k] = 'Z:' + argumente[k].replace('/', '\\')
    subprocess.run([*befehl, '/Qp', *(f'/D{k}={v}' for k, v in argumente.items()),
                    'cpa_workbench.iss'], cwd=HIER, check=True)
    return dist / f'cpa-workbench-{VERSION}-win-x64-setup.exe'


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('system', choices=['linux', 'windows'])
    p.add_argument('--dist', type=Path, default=PROJEKT / 'dist')
    p.add_argument('--ohne-setup', action='store_true')
    a = p.parse_args()
    dist = a.dist.resolve()
    wheels = dist / 'wheels'
    baue_wheels(wheels)
    ergebnis = (baue_linux(dist, wheels) if a.system == 'linux'
                else baue_windows(dist, wheels, not a.ohne_setup))
    print('Fertig:', ergebnis)


if __name__ == '__main__':
    main()
