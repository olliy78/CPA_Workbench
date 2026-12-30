# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Rauchtest der Installer: läuft alles, was ein Bau braucht?  Endet mit 0 oder dem Grund.

Geprüft wird in einer Wegwerfkopie: @OS.COM und Diskettenimage bauen, das Fenster öffnen.
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]


def main():
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    sys.path[:0] = [str(WURZEL), str(WURZEL / 'tools')]
    from cpa_builder import CPABuilder
    from gw_suche import finde_gw
    try:
        print('Greaseweazle:', finde_gw(str(WURZEL)))
    except RuntimeError as fehler:
        print('Greaseweazle:', fehler)              # nur für echte Laufwerke und SCP nötig

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        projekt = Path(tmp) / 'projekt'
        projekt.mkdir()
        for name in ('src', 'config', 'tools', 'prebuilt', 'additions'):
            shutil.copytree(WURZEL / name, projekt / name)
        shutil.copy(WURZEL / 'cpaFormates.cfg', projekt)

        zeilen = []
        try:
            CPABuilder(str(projekt), log_callback=zeilen.append).build(
                'diskimage', {'CONFIG_VARIANT_bc_a5120': 'y', 'CONFIG_BUILD_DISKTYPE_780K': 'y'})
        except Exception as fehler:                                    # noqa: BLE001
            sys.exit('\n'.join(zeilen[-25:]) + f'\nTestbau fehlgeschlagen: {fehler}')
        print('Testbau:', (projekt / 'build' / 'cpadisk.img').stat().st_size, 'Bytes Image')

        from PySide6 import __version__
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        QSettings.setDefaultFormat(QSettings.IniFormat)
        QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tmp)
        app = QApplication([])
        from app.ui.main_window import MainWindow
        fenster = MainWindow(str(projekt))
        fenster.show()
        app.processEvents()
        fenster.close()
        print('Oberfläche: PySide6', __version__)


if __name__ == '__main__':
    for strom in (sys.stdout, sys.stderr):
        if strom is not None:
            strom.reconfigure(encoding='utf-8', errors='replace')
    main()
