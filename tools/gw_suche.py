# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Greaseweazle (gw) finden.  Nachgeladen wird nichts: das macht der Installer."""

import os
import shutil
import sys

FEHLT = ('Greaseweazle (gw) ist nicht installiert. Der Installer der CP/A Workbench bringt es mit; '
         'in einer Git-Arbeitskopie: .venv/bin/pip install -r requirements-gw.txt')


def finde_gw(projekt):
    """Pfad von gw: neben dem laufenden Python, im .venv des Projekts, sonst im PATH."""
    exe = 'gw.exe' if os.name == 'nt' else 'gw'
    venv_bin = os.path.join(projekt, '.venv', 'Scripts' if os.name == 'nt' else 'bin')
    python = os.path.dirname(sys.executable)
    for ordner in (python, os.path.join(python, 'Scripts'), venv_bin):
        if os.path.isfile(os.path.join(ordner, exe)):
            return os.path.join(ordner, exe)
    gefunden = shutil.which('gw')
    if gefunden:
        return gefunden
    raise RuntimeError(FEHLT)
