# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Meldungsstreifen über den Reitern (nach dem Vorbild von k1520emu).

Er trägt, was der Anwender beachten muss.  Flüchtiges gehört in die Statuszeile, alles
Nachschlagbare ins Protokoll.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton

#: Schweregrad → (Rahmen- und Flächenfarbe, Zeichen)
STUFEN = {
    'hinweis': ('91,141,184', 'ℹ'),
    'erfolg':  ('74,150,90', '✔'),
    'warnung': ('192,138,46', '⚠'),
    'fehler':  ('192,80,77', '✖'),
}


class InfoBar(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._zeichen = QLabel()
        self._text = QLabel()
        self._text.setWordWrap(True)
        self._text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        zu = QToolButton()
        zu.setText('✕')
        zu.setAutoRaise(True)
        zu.setToolTip('Meldung schließen')
        zu.clicked.connect(self.verbergen)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 4, 4, 4)
        lay.addWidget(self._zeichen)
        lay.addWidget(self._text, 1)
        lay.addWidget(zu)
        self.stufe = ''
        self.hide()

    def zeige(self, text, stufe='hinweis'):
        farbe, zeichen = STUFEN[stufe]
        self.stufe = stufe
        # Schriftfarbe bleibt die der Palette: so ist der Text auch im dunklen Thema lesbar.
        self.setStyleSheet(f'InfoBar {{ background: rgba({farbe},50);'
                           f' border: 1px solid rgb({farbe}); border-radius: 4px; }}')
        self._zeichen.setText(zeichen)
        self._text.setText(text)
        self.show()

    def verbergen(self):
        self.stufe = ''
        self._text.clear()
        self.hide()

    def text(self):
        return self._text.text()
