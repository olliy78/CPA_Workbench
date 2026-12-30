# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Kconfig-Datei als Formular: links die Bezeichnung, daneben das Feld, rechts die Hilfe."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QGroupBox, QLabel, QLineEdit,
                               QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from cpa_kconfig_parser import KconfigChoice, KconfigConfig, KconfigMenu

PREFIX = 'CONFIG_'
BREITE_BEZEICHNUNG = 210
BREITE_FELD = 380


class Auswahl(QComboBox):
    """Auswahlfeld, das das Mausrad an die Seite weitergibt.

    Sonst verstellt das Rollen durch das Formular im Vorbeigehen Werte, und die landen
    sofort in der .config.
    """

    def wheelEvent(self, ereignis):
        ereignis.ignore()


def hilfe_ohne_quellen(text):
    """Hilfetext ohne die source=-Zeilen, die nur patch_mac.py angehen."""
    zeilen = [z for z in (text or '').strip().split('\n') if not z.strip().startswith('source=')]
    return '\n'.join(zeilen).strip()


def _hilfe_label(text):
    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(Qt.PlainText)
    label.setForegroundRole(QPalette.PlaceholderText)
    label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
    label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    return label


class _Wahl:
    """Eine choice-Gruppe: genau eine Option ist 'y'."""

    def __init__(self, feld, hilfe, configs, allgemein=''):
        self.feld, self.hilfe, self.configs = feld, hilfe, configs
        self.allgemein = allgemein
        # Gesperrtes bleibt sichtbar, mit Grund: sonst sucht man es vergeblich.
        gruende = {}
        for i, c in enumerate(configs):
            if c.gesperrt:
                feld.model().item(i).setEnabled(False)
                feld.setItemData(i, c.gesperrt, Qt.ToolTipRole)
                gruende.setdefault(c.gesperrt, []).append(c.label or c.name)
        # Ein Grund für alles bis auf eine Option: nicht jede einzeln aufzählen.
        self.sperren = '\n'.join(
            f'Nur diese Auswahl möglich: {grund}.' if len(namen) == len(configs) - 1 > 1 else
            f'Nicht wählbar: {", ".join(namen)} – {grund}.' for grund, namen in gruende.items())

    def hilfe_zeigen(self):
        text = hilfe_ohne_quellen(self.configs[self.feld.currentIndex()].help_text)
        self.hilfe.setText('\n'.join(filter(None, (text, self.allgemein, self.sperren))))


class KconfigView(QScrollArea):
    """Rollbare Seite.  ``geaendert`` kommt nur bei Eingaben des Anwenders."""

    geaendert = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.NoFrame)
        self._leeren()

    # ── Aufbau ──────────────────────────────────────────────────────────────

    def _leeren(self):
        self.schalter = {}      # Name → QCheckBox
        self.texte = {}         # Name → QLineEdit
        self.wahlen = []        # _Wahl
        self._seite = QWidget()
        self._lay = QVBoxLayout(self._seite)
        self.setWidget(self._seite)         # löscht die alte Seite

    def zeige_text(self, text):
        self._leeren()
        self._lay.addWidget(_hilfe_label(text))
        self._lay.addStretch(1)

    def zeige(self, kconfig):
        """Formular für eine geparste Kconfig-Datei aufbauen (mit deren Vorgaben)."""
        self._leeren()
        self._elemente(self._lay, kconfig.children)
        self._lay.addStretch(1)

    def _elemente(self, lay, elemente):
        raster = None
        for e in elemente:
            if isinstance(e, KconfigMenu) or (isinstance(e, KconfigConfig)
                                              and e.name.startswith('HINT_')):
                raster = None               # danach beginnt ein neues Raster
                self._kasten(lay, e)
                continue
            if raster is None:
                raster = QGridLayout()
                raster.setHorizontalSpacing(12)
                raster.setColumnMinimumWidth(0, BREITE_BEZEICHNUNG)
                raster.setColumnMinimumWidth(1, BREITE_FELD)
                raster.setColumnStretch(2, 1)
                lay.addLayout(raster)
            if isinstance(e, KconfigChoice):
                self._wahl(raster, e)
            else:
                self._config(raster, e)

    def _kasten(self, lay, e):
        if isinstance(e, KconfigMenu):
            kasten = QGroupBox(e.title)
            self._elemente(QVBoxLayout(kasten), e.children)
        else:
            hilfe = hilfe_ohne_quellen(e.help_text)
            if not hilfe:
                return
            # Die Titel stammen vom alten Textmenü: „=== … [? für Hilfe] ===".
            kasten = QGroupBox((e.label or 'Hinweis').replace('[? für Hilfe]', '').strip(' ='))
            QVBoxLayout(kasten).addWidget(_hilfe_label(hilfe))
        lay.addWidget(kasten)

    def _wahl(self, raster, wahl):
        configs = [c for c in wahl.configs if not c.name.startswith('HINT_')]
        if not configs:
            return
        zeile = raster.rowCount()
        allgemein = hilfe_ohne_quellen(wahl.help_text)
        kurz = '\n' not in allgemein         # Einzeiler rechts daneben, längere Texte darüber
        if not kurz:
            raster.addWidget(_hilfe_label(allgemein), zeile, 0, 1, 3)
            zeile += 1
        feld = Auswahl()
        feld.addItems([c.label or c.name for c in configs])
        namen = [c.name for c in configs]
        if wahl.default in namen:
            feld.setCurrentIndex(namen.index(wahl.default))
        bezeichnung = QLabel((wahl.prompt or 'Auswahl') + ':')
        bezeichnung.setBuddy(feld)
        bezeichnung.setWordWrap(True)
        gruppe = _Wahl(feld, _hilfe_label(''), configs, allgemein if kurz else '')
        gruppe.hilfe_zeigen()
        feld.currentIndexChanged.connect(gruppe.hilfe_zeigen)
        feld.activated.connect(self.geaendert)          # nur der Anwender, nicht setze()
        raster.addWidget(bezeichnung, zeile, 0, Qt.AlignTop)
        raster.addWidget(feld, zeile, 1, Qt.AlignTop | Qt.AlignLeft)
        raster.addWidget(gruppe.hilfe, zeile, 2)
        self.wahlen.append(gruppe)

    def _config(self, raster, cfg):
        zeile = raster.rowCount()
        if cfg.config_type == 'string':
            feld = QLineEdit()
            feld.setMaximumWidth(BREITE_FELD)
            if cfg.default and cfg.default not in ('n', 'y'):
                feld.setText(cfg.default.strip('"\''))
            feld.textEdited.connect(self.geaendert)
            bezeichnung = QLabel((cfg.label or cfg.name) + ':')
            bezeichnung.setBuddy(feld)
            bezeichnung.setWordWrap(True)
            raster.addWidget(bezeichnung, zeile, 0, Qt.AlignTop)
            raster.addWidget(feld, zeile, 1, Qt.AlignTop)
            self.texte[cfg.name] = feld
        else:
            feld = QCheckBox(cfg.label or cfg.name)
            feld.setChecked(cfg.default == 'y')
            feld.clicked.connect(self.geaendert)
            raster.addWidget(feld, zeile, 0, 1, 2, Qt.AlignTop)
            self.schalter[cfg.name] = feld
        hilfe = hilfe_ohne_quellen(cfg.help_text)
        if cfg.gesperrt:
            # Steht er in den Quellen auf an, muss er sich noch ausschalten lassen.
            feld.setEnabled(False)
            feld.toggled.connect(lambda an, f=feld: f.setEnabled(an))
            feld.setToolTip(cfg.gesperrt)
            hilfe = f'Nicht wählbar: {cfg.gesperrt}.\n{hilfe}'
        if hilfe:
            raster.addWidget(_hilfe_label(hilfe), zeile, 2)

    # ── Werte ───────────────────────────────────────────────────────────────

    def setze(self, config, fehlend_ist_aus=True):
        """Werte aus dem Config-Dict in die Felder.

        ``fehlend_ist_aus``: ein Schalter ohne Eintrag ist aus (Systemkonfiguration: was
        patch_mac.py nicht in den Quellen findet, ist dort nicht aktiv).  Bei False gilt
        dann die Vorgabe der Kconfig (Build-Optionen beim ersten Start).
        """
        for name, feld in self.schalter.items():
            if fehlend_ist_aus or PREFIX + name in config:
                feld.setChecked(config.get(PREFIX + name) == 'y')
        for name, feld in self.texte.items():
            wert = config.get(PREFIX + name)
            if wert is not None and wert != 'None':
                feld.setText(wert)
        for w in self.wahlen:
            for i, c in enumerate(w.configs):
                if config.get(PREFIX + c.name) == 'y':
                    w.feld.setCurrentIndex(i)
                    break

    def werte(self):
        """Alle Felder als Config-Einträge ('y', Text oder None für „not set")."""
        aus = {PREFIX + n: 'y' if f.isChecked() else None for n, f in self.schalter.items()}
        aus.update({PREFIX + n: f.text().strip() or None for n, f in self.texte.items()})
        for w in self.wahlen:
            for i, c in enumerate(w.configs):
                aus[PREFIX + c.name] = 'y' if i == w.feld.currentIndex() else None
        return aus
