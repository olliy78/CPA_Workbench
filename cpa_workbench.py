#!/usr/bin/env python3
# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""
CP/A Workbench - Grafisches Konfigurations- und Build-System

Einstiegspunkt der Oberfläche (PySide6/Qt, Paket ``app/``).  Gestartet wird sie über das
Startmenü (Installation) oder ``run_workbench.sh`` / ``run_workbench.bat`` (Git-Arbeitskopie).

Autor:   Olaf Krieger
Lizenz:  MIT (siehe LICENSE)
"""

import importlib.util
import os
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_DIR)


def main():
    if importlib.util.find_spec('PySide6') is None:
        sys.exit('PySide6 fehlt in diesem Python. Bitte mit run_workbench.sh (Windows: '
                 'run_workbench.bat) starten; das Skript sagt, wie man es einrichtet.')
    from app.main import main as qt_main
    return qt_main(PROJECT_DIR)


if __name__ == '__main__':
    sys.exit(main())
