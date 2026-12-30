# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Hauptfenster der CP/A Workbench.

Drei Reiter (Systemvariante, Systemkonfiguration, Build-Optionen), darunter das Protokoll.
Jede Eingabe steht sofort in der ``.config``; in die Assembler-Quellen kommt sie erst mit
„Patch .mac" oder „Bauen" (tools/patch_mac.py).  Gebaut wird in einem Arbeitsfaden, dessen
Meldungen über Signale in die Oberfläche kommen.
"""

import importlib.util
import os
import subprocess
import sys
import threading

from PySide6.QtCore import QObject, QSettings, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPalette
from PySide6.QtWidgets import (QButtonGroup, QLabel, QMainWindow, QMessageBox, QProgressBar,
                               QRadioButton, QScrollArea, QTabWidget, QToolBar, QVBoxLayout,
                               QWidget)

# Builder und Kconfig-Parser liegen in tools/ (auch ohne Oberfläche benutzbar).
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from cpa_builder import CPABuilder                                              # noqa: E402
from cpa_kconfig_parser import parse_kconfig                                    # noqa: E402

from app.ui import actions                                                      # noqa: E402
from app.ui.help_window import HelpWindow                                       # noqa: E402
from app.ui.info_bar import InfoBar                                             # noqa: E402
from app.ui.kconfig_view import KconfigView                                     # noqa: E402
from app.ui.log_dock import LogDock                                             # noqa: E402

#: Kconfig-Schalter → (Build-Ziel des Builders, Text der Statuszeile)
ZIELE = {
    'CONFIG_BUILD_TARGET_OS': ('os', '@OS.COM'),
    'CONFIG_BUILD_TARGET_DISKIMAGE': ('diskimage', 'Image .img'),
    'CONFIG_BUILD_TARGET_DISKIMAGEHFE': ('diskimagehfe', 'Image .hfe'),
    'CONFIG_BUILD_TARGET_DISKIMAGESCP': ('diskimagescp', 'Image .scp'),
    'CONFIG_BUILD_TARGET_WRITEIMAGE': ('writeimage', 'auf Diskette schreiben'),
}


class Bruecke(QObject):
    """Signale des Arbeitsfadens; Qt stellt sie im Faden der Oberfläche zu."""

    meldung = Signal(str)
    fertig = Signal(str)            # Fehlertext, leer = gelungen


class MainWindow(QMainWindow):
    def __init__(self, projekt):
        super().__init__()
        self.projekt = projekt
        self.config_datei = os.path.join(projekt, '.config')
        self.config = {}
        self.variante = ''
        self.baut = False
        self._hilfen = {}

        self.bruecke = Bruecke()
        self.bruecke.meldung.connect(self.log)
        self.bruecke.fertig.connect(self._build_fertig)
        self.builder = CPABuilder(projekt, log_callback=self.bruecke.meldung.emit)

        self.setWindowTitle('CP/A Workbench')
        self.setMinimumSize(900, 600)
        self.resize(1200, 900)
        actions.erzeuge_aktionen(self)
        self._baue_reiter()
        self._baue_menue()
        self._baue_status()
        self._fenster_wiederherstellen()
        self._laden()

    # ── Aufbau ──────────────────────────────────────────────────────────────

    def _baue_reiter(self):
        self.info_bar = InfoBar()
        self.system_view = KconfigView()
        self.build_view = KconfigView()
        self.build_view.zeige(parse_kconfig(os.path.join(self.projekt, 'config', 'Kconfig.build')))
        self.system_view.geaendert.connect(self._eingabe)
        self.build_view.geaendert.connect(self._eingabe)

        self.reiter = QTabWidget()
        self.reiter.addTab(self._varianten_seite(), 'Systemvariante')
        self.reiter.addTab(self.system_view, 'Systemkonfiguration')
        self.reiter.addTab(self.build_view, 'Build-Optionen')

        mitte = QWidget()
        lay = QVBoxLayout(mitte)
        lay.setContentsMargins(6, 4, 6, 4)
        lay.addWidget(self.info_bar)
        lay.addWidget(self.reiter, 1)
        self.setCentralWidget(mitte)

    def _varianten_seite(self):
        seite = QWidget()
        lay = QVBoxLayout(seite)
        hinweis = QLabel('Für welche Hardware soll CP/A gebaut werden? Beim Wechsel liest die '
                         'Workbench die Systemkonfiguration aus den Quellen dieser Variante.')
        hinweis.setWordWrap(True)
        lay.addWidget(hinweis)
        self.varianten_gruppe = QButtonGroup(self)
        self.varianten = {}
        for name, beschreibung in self.builder.get_available_variants():
            knopf = QRadioButton(name)
            self.varianten[name] = knopf
            self.varianten_gruppe.addButton(knopf)
            lay.addSpacing(6)
            lay.addWidget(knopf)
            if beschreibung:
                text = QLabel(beschreibung)
                text.setWordWrap(True)
                text.setIndent(24)
                text.setForegroundRole(QPalette.PlaceholderText)
                lay.addWidget(text)
            knopf.clicked.connect(lambda *_, n=name: self.variante_waehlen(n))
        lay.addStretch(1)
        rollbar = QScrollArea()
        rollbar.setWidgetResizable(True)
        rollbar.setFrameShape(QScrollArea.NoFrame)
        rollbar.setWidget(seite)
        return rollbar

    def _baue_menue(self):
        for titel, namen in actions.MENUES:
            menue = self.menuBar().addMenu(titel)
            actions.fuelle(menue, self, namen)
            if titel == '&Ansicht':
                self.menue_ansicht = menue
        leiste = QToolBar('Symbolleiste', self)
        leiste.setObjectName('haupt')
        leiste.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        actions.fuelle(leiste, self, actions.LEISTE)
        self.addToolBar(leiste)

        self.log_dock = LogDock(self)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.log_dock)
        self.resizeDocks([self.log_dock], [300], Qt.Vertical)
        protokoll = self.log_dock.toggleViewAction()
        protokoll.setText('&Protokoll')
        protokoll.setShortcut('F8')
        zeigen = leiste.toggleViewAction()
        zeigen.setText('&Symbolleiste')
        self.menue_ansicht.addSeparator()
        self.menue_ansicht.addAction(protokoll)
        self.menue_ansicht.addAction(zeigen)

    def _baue_status(self):
        self.st_balken = QProgressBar()
        self.st_balken.setRange(0, 0)           # läuft, ohne Anteil
        self.st_balken.setMaximumWidth(140)
        self.st_balken.hide()
        self.st_zustand = QLabel('Bereit')
        self.st_variante = QLabel()
        self.st_ziel = QLabel()
        for w in (self.st_balken, self.st_zustand, self.st_variante, self.st_ziel):
            if isinstance(w, QLabel):
                w.setMargin(4)
            self.statusBar().addPermanentWidget(w)

    # ── Konfiguration ───────────────────────────────────────────────────────

    def _laden(self):
        self.config = CPABuilder.load_config(self.config_datei)
        self.build_view.setze(self.config, fehlend_ist_aus=False)
        variante = self.builder.get_variant(self.config)
        if variante not in self.varianten:
            variante = next(iter(self.varianten), '')
        if variante:
            self._variante_laden(variante)

    def _einsammeln(self):
        """Alle Felder in self.config übernehmen."""
        for name in [k for k in self.config if k.startswith('CONFIG_VARIANT_')]:
            del self.config[name]
        for name in self.varianten:
            self.config[f'CONFIG_VARIANT_{name}'] = 'y' if name == self.variante else None
        self.config.update(self.system_view.werte())
        self.config.update(self.build_view.werte())

    def _speichern(self):
        self._einsammeln()
        CPABuilder.save_config(self.config, self.config_datei)

    def _eingabe(self):
        self._speichern()
        self._anzeige_pruefen()

    def variante_waehlen(self, name):
        if name != self.variante:
            self._variante_laden(name)

    def _variante_laden(self, name):
        """Systemkonfiguration der Variante aus ihren .mac-Quellen lesen und anzeigen."""
        self.variante = name
        self.varianten[name].setChecked(True)
        kconfig = os.path.join(self.projekt, 'config', name, 'Kconfig.system')
        vorhanden = os.path.isfile(kconfig)
        if vorhanden:
            self.system_view.zeige(parse_kconfig(kconfig))
        else:
            self.system_view.zeige_text(f'Für die Variante „{name}“ gibt es keine '
                                        'Systemkonfiguration (Kconfig.system fehlt).')
        # Die Werte der vorigen Variante dürfen nicht in die neue geraten.
        self.config = {k: v for k, v in self.config.items() if not k.startswith('CONFIG_SYSTEM_')}
        for n in self.varianten:
            self.config[f'CONFIG_VARIANT_{n}'] = 'y' if n == name else None
        self.config.update(self.build_view.werte())
        CPABuilder.save_config(self.config, self.config_datei)
        if vorhanden:
            try:
                self.builder.run_patch_mac(self.config_datei, name, 'extract')
                self.config = CPABuilder.load_config(self.config_datei)
            except Exception as fehler:                                # noqa: BLE001
                self.log(f'[WARNUNG] patch_mac extract: {fehler}')
            self.system_view.setze(self.config)
        self.log(f'[INFO] Variante geladen: {name}')
        self._anzeige_pruefen()

    def build_ziel(self):
        """(Ziel, Text) der gewählten Build-Option."""
        werte = self.build_view.werte()
        return next((ziel for schalter, ziel in ZIELE.items() if werte.get(schalter) == 'y'),
                    ZIELE['CONFIG_BUILD_TARGET_OS'])

    def _anzeige_pruefen(self):
        """Statuszeile nachführen, vor Unzulässigem und unpassendem Diskettentyp warnen."""
        ziel, text = self.build_ziel()
        self.st_variante.setText(self.variante)
        self.st_ziel.setText(text)
        self.info_bar.verbergen()
        if self._maengel_zeigen():
            return
        if ziel != 'os' and self.variante:
            try:
                self.builder._get_disk_format(
                    {**self.build_view.werte(), f'CONFIG_VARIANT_{self.variante}': 'y'})
            except RuntimeError as fehler:
                self.info_bar.zeige(str(fehler), 'warnung')

    def _maengel_zeigen(self):
        """Zeigen, was an der Systemkonfiguration nicht geht; True, wenn es etwas gibt."""
        maengel = self.builder.pruefe_system(self.config)
        if maengel:
            self.info_bar.zeige('So lässt sich das System nicht bauen:\n'
                                + '\n'.join(f'• {m}' for m in maengel), 'fehler')
        return bool(maengel)

    # ── Bauen ───────────────────────────────────────────────────────────────

    def patchen(self):
        """Konfiguration in die .mac-Quellen schreiben; False bei einem Fehler."""
        self._speichern()
        if not self.variante:
            self.info_bar.zeige('Keine Systemvariante gewählt.', 'fehler')
            return False
        if self._maengel_zeigen():
            return False
        if os.path.isfile(os.path.join(self.projekt, 'config', self.variante, 'Kconfig.system')):
            try:
                self.builder.run_patch_mac(self.config_datei, self.variante, 'patch')
            except Exception as fehler:                                # noqa: BLE001
                self.log(f'[FEHLER] patch_mac patch: {fehler}')
                self.info_bar.zeige('Die Konfiguration ließ sich nicht in die Quellen '
                                    f'schreiben: {fehler}', 'fehler')
                return False
            self.log('[INFO] Konfiguration in .mac-Dateien geschrieben.')
        return True

    def clean(self):
        self.builder.clean()

    def bauen(self):
        if self.baut:
            return
        ziel, text = self.build_ziel()
        if ziel == 'writeimage' and QMessageBox.question(
                self, 'Auf Diskette schreiben',
                'Nach dem Bau wird die eingelegte Diskette überschrieben. Ihr bisheriger '
                'Inhalt geht verloren.\n\nFortfahren?',
                QMessageBox.Ok | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Ok:
            return
        self.info_bar.verbergen()
        if not self.patchen():
            return
        self._setze_baut(True, f'Baut: {text}')
        self.log_dock.show()
        config = dict(self.config)

        def arbeit():
            fehler = ''
            try:
                if config.get('CONFIG_BUILD_CLEAN') == 'y':
                    self.builder.clean()
                self.builder.build(ziel, config)
            except Exception as e:                                     # noqa: BLE001
                fehler = str(e) or type(e).__name__
            self.bruecke.fertig.emit(fehler)

        self._faden = threading.Thread(target=arbeit, daemon=True)
        self._faden.start()

    def _build_fertig(self, fehler):
        if fehler:
            self.log(f'[FEHLER] Build fehlgeschlagen: {fehler}')
            self.info_bar.zeige(f'Build fehlgeschlagen: {fehler}', 'fehler')
        else:
            self.log('[FERTIG] Build erfolgreich abgeschlossen.')
            self.info_bar.zeige('Build erfolgreich abgeschlossen.', 'erfolg')
        self._setze_baut(False, 'Fehler' if fehler else 'Bereit')

    def _setze_baut(self, baut, text):
        """Während des Baus sind Aktionen und Reiter gesperrt: beide ändern die Quellen."""
        self.baut = baut
        for a in (self.act_bauen, self.act_patchen, self.act_clean):
            a.setEnabled(not baut)
        self.reiter.setEnabled(not baut)
        self.st_balken.setVisible(baut)
        self.st_zustand.setText(text)

    # ── Protokoll, Werkzeuge, Hilfe ─────────────────────────────────────────

    def log(self, text):
        self.log_dock.append(text)

    def log_leeren(self):
        self.log_dock.clear()

    def _oeffne_ordner(self, pfad):
        os.makedirs(pfad, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(pfad))

    def ordner_oeffnen(self):
        self._oeffne_ordner(os.path.join(self.projekt, CPABuilder.BUILD_DIR))

    def projekt_oeffnen(self):
        self._oeffne_ordner(self.projekt)

    def disktool_starten(self):
        befehl = self.builder.find_disktool_app()
        if befehl is None:
            self.info_bar.zeige(
                'Das k1520DiskTool gehört zu k1520emu (https://github.com/olliy78/k1520emu), '
                'das hier nicht gefunden wurde. Liegt es an einem anderen Ort, die '
                f'Umgebungsvariable {CPABuilder.K1520_HOME_ENV} auf seinen Ordner setzen.')
            return
        image = os.path.join(self.projekt, CPABuilder.BUILD_DIR, 'cpadisk.img')
        subprocess.Popen(befehl + ([image] if os.path.isfile(image) else []), cwd=self.projekt)

    def _skript_starten(self, name):
        """ReadDisk/WriteDisk starten; sie sind noch Tkinter-Programme."""
        if importlib.util.find_spec('_tkinter') is None:
            self.info_bar.zeige(f'{name} braucht tkinter, das hier fehlt (Debian/Ubuntu: '
                                'sudo apt install python3-tk). Alternative: das k1520DiskTool.')
            return
        subprocess.Popen([sys.executable, os.path.join(self.projekt, 'tools', name)],
                         cwd=self.projekt)

    def readdisk_starten(self):
        self._skript_starten('readDiskUI.py')

    def writedisk_starten(self):
        self._skript_starten('writeDiskUI.py')

    def _hilfe(self, titel, *pfad):
        if titel not in self._hilfen:
            self._hilfen[titel] = HelpWindow(self, titel, os.path.join(self.projekt, *pfad))
        fenster = self._hilfen[titel]
        fenster.show()
        fenster.raise_()
        fenster.activateWindow()

    def readme_zeigen(self):
        self._hilfe('Handbuch - CP/A Workbench', 'README.md')

    def cpa_doc_zeigen(self):
        self._hilfe('CP/A-Dokumentation', 'doc', 'cpa_doc.txt')

    def version(self):
        try:
            with open(os.path.join(self.projekt, 'VERSION'), encoding='utf-8') as f:
                return f.read().strip()
        except OSError:
            return ''

    def ueber_zeigen(self):
        QMessageBox.about(self, 'Über CP/A Workbench',
                          f'<b>CP/A Workbench {self.version()}</b><br>Konfigurieren und Bauen des Betriebssystems '
                          'CP/A für A5120 und PC 1715.<br><br>© 2026 Olaf Krieger, MIT-Lizenz<br>'
                          '<a href="https://github.com/olliy78/CPA_Workbench">'
                          'github.com/olliy78/CPA_Workbench</a>')

    # ── Fenster ─────────────────────────────────────────────────────────────

    def _fenster_wiederherstellen(self):
        s = QSettings()
        if s.contains('geometrie'):
            self.restoreGeometry(s.value('geometrie'))
            self.restoreState(s.value('aufteilung'))

    def closeEvent(self, ereignis):
        if self.baut and QMessageBox.question(
                self, 'Beenden', 'Der Build läuft noch. Trotzdem beenden?',
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            ereignis.ignore()
            return
        s = QSettings()
        s.setValue('geometrie', self.saveGeometry())
        s.setValue('aufteilung', self.saveState())
        ereignis.accept()
