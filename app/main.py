# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""Anwendung anlegen und das Hauptfenster zeigen."""

import os
import signal
import sys

from PySide6.QtCore import QCoreApplication, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication


def main(projekt):
    # Wie im Emulator: Qts eigene Dateidialoge, auf jedem Desktop gleich.
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs, True)
    if sys.platform == 'win32':
        # Sonst zeigt die Taskleiste das Symbol von Python.
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('olliy78.CPAWorkbench')
    app = QApplication(sys.argv)
    # Unter diesen Namen legt QSettings Fenstergröße und Aufteilung ab.
    app.setOrganizationName('CPA_Workbench')
    app.setApplicationName('CP/A Workbench')
    app.setDesktopFileName('cpa-workbench')     # ordnet das Fenster dem Startmenü-Eintrag zu
    app.setWindowIcon(QIcon(os.path.join(projekt, 'tools', 'cpa_workbench.png')))

    # Strg+C im Terminal: Qts Ereignisschleife kehrt sonst nie nach Python zurück.
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    ticker = QTimer()
    ticker.timeout.connect(lambda: None)
    ticker.start(200)

    from app.ui.main_window import MainWindow
    fenster = MainWindow(projekt)
    fenster.show()
    return app.exec()
