# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Mitgelieferte Symbole (SVG aus k1520emu), eingefärbt in der Textfarbe der Palette.

``QIcon.fromTheme()`` liefert unter Windows nichts; deshalb liegen die Zeichnungen bei.
"""

from functools import lru_cache
from pathlib import Path

from PySide6.QtGui import QGuiApplication, QIcon, QPalette, QPixmap

ICON_DIR = Path(__file__).resolve().parents[1] / 'icons'
GROESSEN = (16, 22, 32, 48)


@lru_cache(maxsize=None)
def _gebaut(name, farbe):
    quelle = (ICON_DIR / f'{name}.svg').read_text(encoding='utf-8').replace('currentColor', farbe)
    symbol = QIcon()
    for kante in GROESSEN:
        # Je Größe neu rastern, sonst franst der dünne Strich aus.
        bild = QPixmap()
        if bild.loadFromData(quelle.replace('width="24" height="24"',
                                            f'width="{kante}" height="{kante}"').encode(), 'SVG'):
            symbol.addPixmap(bild)
    return symbol


def icon(name):
    """Symbol ``name`` in der aktuellen Vordergrundfarbe."""
    return _gebaut(name, QGuiApplication.palette().color(QPalette.ButtonText).name())
