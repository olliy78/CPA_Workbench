# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Das Protokoll: Ausgaben von Builder, M80 und LINKMT, andockbar am unteren Rand."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontDatabase, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QDockWidget, QPlainTextEdit

#: Zeilenanfang → Farbe.  Mittlere Helligkeit, lesbar auf hellem und dunklem Grund.
FARBEN = (
    (('[FEHLER]', '[ERROR]'), '#d0453f'),
    (('[WARNUNG]',), '#b9770e'),
    (('[STEP', '[START]', '[URLADER]'), '#2f7fc4'),
    (('[DONE]', '[FERTIG]', '[ENDE]'), '#2e9150'),
)


class LogDock(QDockWidget):
    def __init__(self, parent=None):
        super().__init__('Protokoll', parent)
        self.setObjectName('protokoll')          # für saveState()
        self.setAllowedAreas(Qt.BottomDockWidgetArea | Qt.RightDockWidgetArea
                             | Qt.LeftDockWidgetArea)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(20000)
        self.text.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.setWidget(self.text)

    def append(self, meldung):
        """Zeile anhängen; mitgerollt wird nur, wenn die Anzeige schon unten steht."""
        leiste = self.text.verticalScrollBar()
        unten = leiste.value() >= leiste.maximum() - 2
        format_ = QTextCharFormat()
        for anfaenge, farbe in FARBEN:
            if meldung.startswith(anfaenge):
                format_.setForeground(QColor(farbe))
                break
        # Eigener Cursor: der sichtbare trägt eine Markierung des Anwenders.
        cursor = QTextCursor(self.text.document())
        cursor.movePosition(QTextCursor.End)
        if not self.text.document().isEmpty():
            cursor.insertBlock()
        # M80 gibt Steuerzeichen aus (Backspace), die Qt als Kästchen zeichnen würde.
        cursor.insertText(''.join(z for z in meldung if z >= ' ' or z in '\t\n'), format_)
        if unten:
            leiste.setValue(leiste.maximum())

    def clear(self):
        self.text.clear()

    def inhalt(self):
        return self.text.toPlainText()
