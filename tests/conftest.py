"""Gemeinsames aller Tests.  Aufruf: ./run_tests.sh  (Ebenen: tests/README.md)."""

import os
import shutil
import sys
import time
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
# Aus einem Git-Hook gestartet zeigten diese Variablen Unterprozesse auf das echte Repo.
for _name in [n for n in os.environ if n.startswith('GIT_')]:
    del os.environ[_name]

import pytest                                                # noqa: E402

PROJEKT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJEKT), str(PROJEKT / 'tools'), str(PROJEKT / 'packaging')]

VARIANTEN = ['bc_a5120', 'bc_a5120_920615', 'cpa_a5120', 'cpa_k8915', 'cpa_pc1715', 'cpa_prg710', 'gide_a5120', 'pc_1715']


def kopiere_projekt(ziel):
    """Kopie zum Verändern: Tests rühren weder Quellen noch .config des Anwenders an."""
    shutil.copytree(PROJEKT, ziel, ignore=shutil.ignore_patterns(
        '.*', 'build', 'dist', 'Disketten', 'installer', 'examples', '__pycache__', '16bitTest'))
    return ziel


@pytest.fixture
def projekt(tmp_path):
    return kopiere_projekt(tmp_path / 'projekt')


def bau_config(variante, **weitere):
    typ = '800K' if variante.endswith('1715') else 'K8915' if variante.endswith(('k8915', 'prg710')) else '780K'
    return {f'CONFIG_VARIANT_{variante}': 'y', f'CONFIG_BUILD_DISKTYPE_{typ}': 'y', **weitere}


_gebaut = {}


@pytest.fixture
def gebaut(request, tmp_path_factory):
    """Aufruf ``gebaut(variante)`` → (Projektordner, Ausgaben).

    Das Ergebnis liegt in ``ergebnis/``.  Je Variante wird nur einmal gebaut: Tests, die sie benutzen, tragen dieselbe
    xdist_group und laufen damit im selben Prozess.
    """
    def baue(variante):
        if variante not in _gebaut:
            from cpa_builder import CPABuilder
            ordner = kopiere_projekt(tmp_path_factory.mktemp(variante) / 'projekt')
            zeilen = []
            CPABuilder(str(ordner), log_callback=zeilen.append).build(
                'diskimagehfe', bau_config(variante, CONFIG_BUILD_LISTING='y'))
            # Beiseite: weitere Bauläufe im selben Ordner räumen build/ um.
            shutil.copytree(ordner / 'build', ordner / 'ergebnis')
            _gebaut[variante] = ordner, zeilen
        return _gebaut[variante]
    return baue


# ── Oberfläche ──────────────────────────────────────────────────────────────

@pytest.fixture(scope='session')
def qt_app():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    app.setOrganizationName('CPA_Workbench_Test')
    app.setApplicationName('Test')
    return app


@pytest.fixture
def fenster_bauer(qt_app, projekt, tmp_path, monkeypatch):
    """Baut Hauptfenster auf der Projektkopie; ein zweites sieht dieselben Einstellungen."""
    from PySide6.QtCore import QSettings
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import QMessageBox

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / 'qt'))

    # Ein modales Fenster hielte den Testlauf an; wer eines erwartet, ersetzt das selbst.
    def unerwartet(*a, **k):
        raise AssertionError(f'unerwartetes Meldungsfenster: {a[1:3]}')
    for name in ('question', 'about', 'warning', 'critical', 'information'):
        monkeypatch.setattr(QMessageBox, name, unerwartet)
    monkeypatch.setattr(QDesktopServices, 'openUrl', unerwartet)

    from app.ui.main_window import MainWindow
    gebaute = []

    def baue():
        f = MainWindow(str(projekt))
        gebaute.append(f)
        f.show()
        qt_app.processEvents()
        return f
    yield baue
    for f in gebaute:
        f.baut = False
        f.close()
        f.deleteLater()
    qt_app.processEvents()


@pytest.fixture
def fenster(fenster_bauer):
    return fenster_bauer()


@pytest.fixture
def warte(qt_app):
    def warten(bedingung, sekunden=60):
        ende = time.monotonic() + sekunden
        while not bedingung():
            qt_app.processEvents()
            time.sleep(0.01)
            assert time.monotonic() < ende, 'Zeit abgelaufen'
        qt_app.processEvents()
    return warten
