# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Hilfefenster mit Inhaltsverzeichnis und Suche (nach dem Vorbild von k1520emu).

Markdown setzt Qt selbst.  Reiner Text (cpa_doc.txt) erscheint unverändert in fester
Schrittweite und ohne Inhaltsverzeichnis.
"""

import re
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import (QDesktopServices, QFontDatabase, QKeySequence, QShortcut,
                           QTextCursor)
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QSplitter, QTextBrowser, QVBoxLayout, QWidget)

STIL = """
h1 { font-size: 20pt; }
h2 { font-size: 14pt; }
h3 { font-size: 12pt; }
p, li { line-height: 130%; }
th, td { padding: 3px 9px; }
"""


#: Bilder passen so ohne waagerechtes Rollen ins Fenster.
BILDBREITE = 660


def anker(ueberschrift):
    """Überschrift → Ankername, wie GitHub ihn bildet."""
    return re.sub(r'[^\w\- ]', '', ueberschrift.lower()).replace(' ', '-')


class HelpWindow(QWidget):
    """Nicht modal: man liest nach und arbeitet weiter."""

    def __init__(self, parent, titel, pfad):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle(titel)
        self.resize(1000, 720)
        self.pfad = Path(pfad)

        self.browser = QTextBrowser()
        self.browser.setOpenLinks(False)
        self.browser.anchorClicked.connect(self._verweis)
        self.inhalt = QListWidget()
        self.inhalt.setMaximumWidth(300)
        self.inhalt.itemActivated.connect(self._springe_zu_eintrag)
        self.inhalt.currentItemChanged.connect(lambda neu, _: self._springe_zu_eintrag(neu))

        self.suchfeld = QLineEdit()
        self.suchfeld.setPlaceholderText('Suchen …')
        self.suchfeld.setClearButtonEnabled(True)
        self.suchfeld.returnPressed.connect(self.weitersuchen)
        weiter = QPushButton('Weiter')
        weiter.clicked.connect(self.weitersuchen)
        self.meldung = QLabel()
        kopf = QHBoxLayout()
        kopf.addWidget(self.suchfeld, 1)
        kopf.addWidget(weiter)
        kopf.addWidget(self.meldung)

        teiler = QSplitter(Qt.Horizontal)
        teiler.addWidget(self.inhalt)
        teiler.addWidget(self.browser)
        teiler.setStretchFactor(1, 1)
        lay = QVBoxLayout(self)
        lay.addLayout(kopf)
        lay.addWidget(teiler, 1)

        QShortcut(QKeySequence.Find, self, self.suchfeld.setFocus)
        QShortcut(QKeySequence.FindNext, self, self.weitersuchen)
        QShortcut(QKeySequence(Qt.Key_Escape), self, self.close)
        self._laden()

    def _laden(self):
        try:
            text = self.pfad.read_text(encoding='utf-8', errors='replace')
        except OSError as fehler:
            text = f'Die Datei ließ sich nicht lesen:\n\n{fehler}\n'
        dok = self.browser.document()
        if self.pfad.suffix != '.md':
            self.browser.setLineWrapMode(QTextBrowser.NoWrap)
            self.browser.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
            self.browser.setPlainText(text)
            self.inhalt.hide()
            return
        # Ein Formatblatt wirkt nur auf HTML, nicht auf eingelesenes Markdown.
        # Abzeichen (shields.io) kämen aus dem Netz; hier blieben nur leere Rahmen.
        text = re.sub(r'(?m)^\[!\[.*\n', '', text)
        self.browser.setSearchPaths([str(self.pfad.parent)])
        dok.setMarkdown(text)
        html = re.sub(r'<img src="', f'<img width="{BILDBREITE}" src="', dok.toHtml())
        dok.setDefaultStyleSheet(STIL)
        dok.setHtml(html)
        block = dok.begin()
        while block.isValid():
            ebene = block.blockFormat().headingLevel()
            if ebene in (2, 3):
                eintrag = QListWidgetItem('    ' * (ebene - 2) + block.text())
                eintrag.setData(Qt.UserRole, block.position())
                self.inhalt.addItem(eintrag)
            block = block.next()
        self.browser.moveCursor(QTextCursor.Start)

    def _springe_zu_eintrag(self, eintrag):
        if eintrag is None:
            return
        cursor = self.browser.textCursor()
        cursor.setPosition(eintrag.data(Qt.UserRole))
        # Erst ans Ende, dann zurück: so steht die Überschrift am oberen Rand.
        leiste = self.browser.verticalScrollBar()
        leiste.setValue(leiste.maximum())
        self.browser.setTextCursor(cursor)
        self.browser.ensureCursorVisible()

    def springe_zu(self, ankername):
        """Zum Abschnitt mit diesem Anker; False, wenn es ihn nicht gibt."""
        for i in range(self.inhalt.count()):
            if anker(self.inhalt.item(i).text().strip()) == ankername:
                self.inhalt.setCurrentRow(i)
                return True
        return False

    def weitersuchen(self):
        """Nächste Fundstelle; am Ende einmal von vorn."""
        wort = self.suchfeld.text().strip()
        self.meldung.clear()
        if not wort or self.browser.find(wort):
            return bool(wort)
        self.browser.moveCursor(QTextCursor.Start)
        gefunden = self.browser.find(wort)
        self.meldung.setText('von vorn' if gefunden else f'„{wort}“ nicht gefunden')
        return gefunden

    def _verweis(self, url):
        if url.scheme():
            QDesktopServices.openUrl(url)
        elif url.hasFragment() and not url.path():
            self.springe_zu(url.fragment(QUrl.FullyDecoded))
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.pfad.parent / url.path())))
