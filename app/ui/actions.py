# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Alle Aktionen des Hauptfensters an einer Stelle (Muster: k1520emu).

Menü und Symbolleiste zeigen dieselbe ``QAction``; wer sie sperrt, sperrt sie überall.
``erzeuge_aktionen(fenster)`` legt sie als ``fenster.act_<name>`` ab.
"""

from PySide6.QtGui import QAction, QKeySequence

from app.ui.icons import icon

#: (Name, Menütext, Text der Leiste, Symbol, Kürzel, Statustext, Methode des Fensters)
AKTIONEN = [
    ('ordner', 'Build-&Ordner öffnen', 'Build-Ordner', 'folder', None,
     'Den Ordner build/ mit den Ergebnissen öffnen', 'ordner_oeffnen'),
    ('projekt', '&Projektverzeichnis öffnen', 'Projekt', None, None,
     'Das Projektverzeichnis im Dateimanager öffnen', 'projekt_oeffnen'),
    ('beenden', '&Beenden', 'Beenden', None, 'Ctrl+Q', 'Die Workbench beenden', 'close'),

    ('bauen', '&Bauen', 'Bauen', 'power', 'Ctrl+B',
     'Konfiguration in die Quellen schreiben und das gewählte Build-Ziel bauen', 'bauen'),
    ('patchen', 'Konfiguration in .mac &schreiben', 'Patch .mac', 'save', 'Ctrl+S',
     'Die Systemkonfiguration in die Assembler-Quellen schreiben, ohne zu bauen', 'patchen'),
    ('clean', '&Clean', 'Clean', 'delete', None, 'Den Ordner build/ leeren', 'clean'),

    ('disktool', 'k1520&DiskTool', 'DiskTool', 'drives', None,
     'Disketten und Images bearbeiten (Programm aus k1520emu)', 'disktool_starten'),
    ('readdisk', '&ReadDisk (Diskette einlesen)', 'ReadDisk', None, None,
     'Dateien von einer Diskette oder einem Image holen', 'readdisk_starten'),
    ('writedisk', '&WriteDisk (Diskette schreiben)', 'WriteDisk', None, None,
     'Einen Ordner als Image oder Diskette schreiben', 'writedisk_starten'),

    ('log_leeren', 'Protokoll &leeren', 'Leeren', None, 'Ctrl+L',
     'Den Text im Protokoll löschen', 'log_leeren'),

    ('readme', '&Handbuch (README)', 'Handbuch', 'help', 'F1',
     'Bedienung und Build-System', 'readme_zeigen'),
    ('cpa_doc', '&CP/A-Dokumentation', 'CP/A-Doku', None, None,
     'Die Originaldokumentation doc/cpa_doc.txt', 'cpa_doc_zeigen'),
    ('ueber', 'Ü&ber CP/A Workbench', 'Über', None, None, 'Herkunft und Lizenz', 'ueber_zeigen'),
]

MENUES = [
    ('&Datei', ['ordner', 'projekt', None, 'beenden']),
    ('&Build', ['bauen', 'patchen', 'clean']),
    ('&Werkzeuge', ['disktool', None, 'readdisk', 'writedisk']),
    ('&Ansicht', ['log_leeren']),
    ('&Hilfe', ['readme', 'cpa_doc', None, 'ueber']),
]

LEISTE = ['bauen', 'patchen', 'clean', None, 'ordner', 'disktool', None, 'readme']


def erzeuge_aktionen(fenster):
    for name, text, kurz, bild, kuerzel, tipp, methode in AKTIONEN:
        a = QAction(text, fenster)
        a.setIconText(kurz)
        if bild:
            a.setIcon(icon(bild))
        if kuerzel:
            a.setShortcut(QKeySequence(kuerzel))
        a.setStatusTip(tipp)
        a.setToolTip(f'{tipp} ({kuerzel.replace("Ctrl", "Strg")})' if kuerzel else tipp)
        # `triggered` reicht ein `checked` durch, das die Methoden nicht wollen.
        a.triggered.connect(lambda *_, f=getattr(fenster, methode): f())
        setattr(fenster, f'act_{name}', a)


def fuelle(ziel, fenster, namen):
    """Menü oder Leiste aus einer Namensliste füllen (None = Trenner)."""
    for name in namen:
        if name is None:
            ziel.addSeparator()
        else:
            ziel.addAction(getattr(fenster, f'act_{name}'))
