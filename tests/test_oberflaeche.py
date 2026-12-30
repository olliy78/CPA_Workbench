"""Oberfläche: Konfiguration laden, ändern, in die Quellen schreiben, bauen, Hilfe.

Bedient wird wie vom Anwender: Mausklicks, Tasten und Aktionen, nicht die inneren Methoden.
"""

import re
import shutil

import pytest
from conftest import PROJEKT, VARIANTEN
from cpa_builder import CPABuilder
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QAction, QColor, QDesktopServices, QKeySequence, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

from app.ui import actions
from app.ui.kconfig_view import hilfe_ohne_quellen


def quellen(projekt):
    return {p.relative_to(projekt): p.read_bytes() for p in (projekt / 'src').rglob('*')
            if p.is_file()}


def config(projekt):
    return CPABuilder.load_config(str(projekt / '.config'))


def schalte(view, name, an=True):
    feld = view.schalter[name]
    if feld.isChecked() != an:
        feld.click()


def waehle(view, name):
    """Option einer choice-Gruppe so wählen, wie es der Anwender tut."""
    for w in view.wahlen:
        namen = [c.name for c in w.configs]
        if name in namen:
            w.feld.setCurrentIndex(namen.index(name))
            w.feld.activated.emit(namen.index(name))
            return
    raise KeyError(name)


@pytest.mark.parametrize('variante', VARIANTEN)
def test_laden_und_patchen_ohne_aenderung_laesst_die_quellen_gleich(fenster, projekt, variante):
    vorher = quellen(projekt)
    fenster.variante_waehlen(variante)
    assert fenster.builder.get_variant(config(projekt)) == variante
    assert fenster.patchen(), fenster.log_dock.inhalt()
    # patch_mac.py schneidet in bearbeiteten Zeilen Leerzeichen am Ende ab; das ist egal.
    def ohne_rand(dateien):
        return {p: [z.rstrip() for z in b.split(b'\n')] for p, b in dateien.items()}
    assert ohne_rand(quellen(projekt)) == ohne_rand(vorher)


@pytest.mark.parametrize('variante', VARIANTEN)
def test_felder_zeigen_was_in_den_quellen_steht(fenster, projekt, variante):
    """Aus den Quellen gelesene Werte = Werte, die die Felder zurückgeben."""
    fenster.variante_waehlen(variante)
    gelesen = {k: v for k, v in fenster.config.items() if k.startswith('CONFIG_SYSTEM_')}
    felder = fenster.system_view.werte()
    abweichend = {k: (v, felder[k]) for k, v in gelesen.items()
                  if k in felder and (v or None) != felder[k]}
    assert not abweichend


def test_aenderung_kommt_in_die_quellen_und_zurueck(fenster, projekt):
    fenster.variante_waehlen('bc_a5120')
    vorher = quellen(projekt)
    waehle(fenster.system_view, 'SYSTEM_CPUCLK_40')
    assert config(projekt)['CONFIG_SYSTEM_CPUCLK_40'] == 'y'
    assert config(projekt)['CONFIG_SYSTEM_CPUCLK_25'] is None
    assert quellen(projekt) == vorher, 'die .config allein ändert keine Quellen'
    assert fenster.patchen()
    assert [str(p) for p, b in quellen(projekt).items() if b != vorher[p]] == [
        'src/bc_a5120/bios.mac']
    fenster.variante_waehlen('pc_1715')
    fenster.variante_waehlen('bc_a5120')
    assert fenster.system_view.werte()['CONFIG_SYSTEM_CPUCLK_40'] == 'y'


def test_vorgaben_beim_ersten_start(fenster, projekt):
    """Ohne .config gelten die Vorgaben der Kconfig.build."""
    c = config(projekt)
    assert c['CONFIG_BUILD_CLEAN'] == 'y'
    assert c['CONFIG_BUILD_DISKTYPE_780K'] == 'y'
    assert fenster.build_ziel()[0] == 'os'


def test_mausrad_verstellt_keine_auswahl(fenster):
    feld = fenster.system_view.wahlen[0].feld
    ereignis = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, -120), QPoint(0, -120),
                           Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    vorher = feld.currentIndex()
    feld.wheelEvent(ereignis)
    assert feld.currentIndex() == vorher and not ereignis.isAccepted()


def test_unpassender_diskettentyp_warnt_sofort(fenster):
    fenster.variante_waehlen('pc_1715')
    assert fenster.info_bar.stufe == ''                 # nur @OS.COM: Typ ist egal
    waehle(fenster.build_view, 'BUILD_TARGET_DISKIMAGE')
    assert fenster.info_bar.stufe == 'warnung' and '800K' in fenster.info_bar.text()
    waehle(fenster.build_view, 'BUILD_DISKTYPE_800K')
    assert fenster.info_bar.stufe == ''


def test_gesperrte_optionen_sind_sichtbar_aber_nicht_waehlbar(fenster):
    fenster.variante_waehlen('bc_a5120')
    view = fenster.system_view
    cpu = next(w for w in view.wahlen if w.configs[0].name == 'SYSTEM_CPU_K2521')
    frei = {c.name for i, c in enumerate(cpu.configs) if cpu.feld.model().item(i).isEnabled()}
    assert frei == {'SYSTEM_CPU_K2526'}
    assert 'Nicht wählbar: K2521' in cpu.hilfe.text()
    cpu.feld.setFocus()
    vorher = cpu.feld.currentIndex()
    for taste in (Qt.Key_Up, Qt.Key_Down):
        QTest.keyClick(cpu.feld, taste)
        assert cpu.feld.currentIndex() == vorher
    platte = view.schalter['SYSTEM_HARDDISK_SUPPORT']
    assert not platte.isEnabled() and platte.toolTip()


def test_gesperrter_schalter_laesst_sich_ausschalten(fenster_bauer, projekt):
    """Er kann aus einer älteren Fassung noch in den Quellen stehen."""
    bios = projekt / 'src' / 'bc_a5120' / 'bios.mac'
    text, anzahl = re.subn(rb'(?m)^(hdsk\s+equ\s+)0', rb'\g<1>1', bios.read_bytes(), count=1)
    assert anzahl
    bios.write_bytes(text)
    fenster = fenster_bauer()
    fenster.variante_waehlen('bc_a5120')
    platte = fenster.system_view.schalter['SYSTEM_HARDDISK_SUPPORT']
    assert fenster.info_bar.stufe == 'fehler' and platte.isEnabled()
    platte.click()
    assert fenster.info_bar.stufe == '' and not platte.isEnabled()


def test_unzulaessige_konfiguration_wird_sofort_gemeldet_und_nicht_gebaut(fenster, projekt):
    fenster.variante_waehlen('bc_a5120')
    vorher = quellen(projekt)
    schalte(fenster.system_view, 'SYSTEM_MONITOR')
    schalte(fenster.system_view, 'SYSTEM_STOP_FUNCTION', False)
    assert fenster.info_bar.stufe == 'fehler' and 'STOP-Taste' in fenster.info_bar.text()
    fenster.act_patchen.trigger()
    fenster.act_bauen.trigger()
    assert not fenster.baut and quellen(projekt) == vorher
    schalte(fenster.system_view, 'SYSTEM_STOP_FUNCTION')
    assert fenster.info_bar.stufe == ''


def test_diskette_ueberschreiben_nur_nach_rueckfrage(fenster, monkeypatch):
    fenster.variante_waehlen('bc_a5120')
    waehle(fenster.build_view, 'BUILD_TARGET_WRITEIMAGE')
    fragen = []
    monkeypatch.setattr(QMessageBox, 'question',
                        lambda *a, **k: fragen.append(a[2]) or QMessageBox.Cancel)
    fenster.bauen()
    assert len(fragen) == 1 and not fenster.baut


# ── Eingaben mit Maus und Tastatur ──────────────────────────────────────────

def test_variante_per_mausklick(fenster, projekt):
    for name in ('pc_1715', 'gide_a5120'):
        knopf = fenster.varianten[name]
        QTest.mouseClick(knopf, Qt.LeftButton, pos=QPoint(8, knopf.height() // 2))
        assert fenster.st_variante.text() == name
        assert fenster.builder.get_variant(config(projekt)) == name


def test_schalter_und_textfeld_landen_sofort_in_der_config(fenster, projekt):
    fenster.variante_waehlen('gide_a5120')
    fenster.reiter.setCurrentWidget(fenster.system_view)
    feld = fenster.system_view.texte['SYSTEM_VERSJ']
    feld.selectAll()
    QTest.keyClicks(feld, '26')
    assert config(projekt)['CONFIG_SYSTEM_VERSJ'] == '26'
    schalter = fenster.system_view.schalter['SYSTEM_RTCGUNX']
    vorher = schalter.isChecked()
    schalter.setFocus()
    QTest.keyClick(schalter, Qt.Key_Space)
    assert schalter.isChecked() != vorher
    assert config(projekt)['CONFIG_SYSTEM_RTCGUNX'] == ('y' if not vorher else None)


def test_hilfetext_folgt_der_auswahl(fenster):
    fenster.variante_waehlen('bc_a5120')
    gruppe = next(w for w in fenster.system_view.wahlen
                  if len({hilfe_ohne_quellen(c.help_text) for c in w.configs}) > 1)
    texte = set()
    for i in range(len(gruppe.configs)):
        gruppe.feld.setCurrentIndex(i)
        texte.add(gruppe.hilfe.text())
        assert 'source=' not in gruppe.hilfe.text()
    assert len(texte) > 1


def test_variante_ohne_systemkonfiguration(fenster, projekt):
    shutil.rmtree(projekt / 'config' / 'bc_a5120_920615')
    fenster.variante_waehlen('bc_a5120_920615')
    assert not fenster.system_view.wahlen
    assert fenster.patchen()


def test_unbekannte_variante_in_der_config_faellt_auf_die_erste_zurueck(fenster_bauer, projekt):
    (projekt / '.config').write_text('CONFIG_VARIANT_gibtsnicht=y\n')
    assert fenster_bauer().variante == VARIANTEN[0]


# ── Aktionen, Kürzel, Handbuch ──────────────────────────────────────────────

def test_jede_bedienung_ist_eine_aktion_mit_erklaerung(fenster):
    im_menue = {n for _, namen in actions.MENUES for n in namen if n}
    assert im_menue == {a[0] for a in actions.AKTIONEN}
    for name in im_menue:
        assert getattr(fenster, f'act_{name}').statusTip(), name
    for name in filter(None, actions.LEISTE):
        assert not getattr(fenster, f'act_{name}').icon().isNull(), name


def kuerzel(fenster):
    return {a.shortcut().toString(): a.text() for a in fenster.findChildren(QAction)
            if not a.shortcut().isEmpty()}


def test_kein_kuerzel_belegt_eine_einfache_taste(fenster):
    assert not [k for k in kuerzel(fenster) if not re.fullmatch(r'F\d+|Ctrl\+.+', k)]


def test_kuerzel_im_handbuch_und_im_fenster_sind_dieselben(fenster):
    text = (PROJEKT / 'README.md').read_text(encoding='utf-8')
    tabelle = text.split('| Taste | Wirkung |', 1)[1].split('\n\n', 1)[0]
    im_buch = {QKeySequence(k.replace('Strg', 'Ctrl')).toString()
               for k in re.findall(r'^\| `([^`]+)`', tabelle, re.M)}
    assert im_buch == set(kuerzel(fenster))


def test_kuerzel_wirken(fenster, qt_app):
    fenster.activateWindow()
    fenster.log('Zeile')
    QTest.keyClick(fenster, Qt.Key_L, Qt.ControlModifier)
    assert fenster.log_dock.inhalt() == ''
    assert fenster.log_dock.isVisible()
    QTest.keyClick(fenster, Qt.Key_F8)
    assert not fenster.log_dock.isVisible()


def test_handbuch(fenster, qt_app):
    fenster.act_readme.trigger()
    hilfe = fenster._hilfen['Handbuch - CP/A Workbench']
    assert hilfe.isVisible()
    eintraege = [hilfe.inhalt.item(i).text().strip() for i in range(hilfe.inhalt.count())]
    ueberschriften = re.findall(r'^#{2,3} (.+)$',
                                (PROJEKT / 'README.md').read_text(encoding='utf-8'), re.M)
    assert [e.replace('`', '') for e in ueberschriften] == eintraege
    from app.ui.help_window import anker
    assert all(hilfe.springe_zu(anker(e)) for e in eintraege)
    assert not hilfe.springe_zu('gibt-es-nicht')

    hilfe.suchfeld.setText('cparun')
    QTest.keyClick(hilfe.suchfeld, Qt.Key_Return)
    assert hilfe.browser.textCursor().selectedText().lower() == 'cparun'
    hilfe.suchfeld.setText('xyzzy')
    assert not hilfe.weitersuchen() and 'nicht gefunden' in hilfe.meldung.text()
    # Beim zweiten Mal dasselbe Fenster
    fenster.act_readme.trigger()
    assert fenster._hilfen['Handbuch - CP/A Workbench'] is hilfe
    qt_app.processEvents()                  # das Fenster muss für Kürzel aktiv sein
    QTest.keyClick(hilfe, Qt.Key_Escape)
    assert not hilfe.isVisible()


def test_verweise_im_handbuch_fuehren_zu_vorhandenen_dateien():
    text = (PROJEKT / 'README.md').read_text(encoding='utf-8')
    ziele = re.findall(r'\]\((?!https?:|#)([^)#]+)\)', text)
    assert ziele and not [z for z in ziele if not (PROJEKT / z).exists()]


def test_cpa_dokumentation(fenster):
    fenster.act_cpa_doc.trigger()
    assert 'CP/A' in fenster._hilfen['CP/A-Dokumentation'].browser.toPlainText()


def test_ueber_nennt_die_version(fenster, monkeypatch):
    texte = []
    monkeypatch.setattr(QMessageBox, 'about', lambda *a: texte.append(a[2]))
    fenster.act_ueber.trigger()
    assert (PROJEKT / 'VERSION').read_text().strip() in texte[0]


# ── Ordner und Werkzeuge öffnen ─────────────────────────────────────────────

def test_ordner_oeffnen(fenster, projekt, monkeypatch):
    offen = []
    monkeypatch.setattr(QDesktopServices, 'openUrl', lambda u: offen.append(u.toLocalFile()))
    fenster.act_ordner.trigger()
    fenster.act_projekt.trigger()
    assert offen == [str(projekt / 'build'), str(projekt)]
    assert (projekt / 'build').is_dir()


@pytest.fixture
def gestartet(monkeypatch):
    befehle = []
    monkeypatch.setattr('app.ui.main_window.subprocess.Popen',
                        lambda befehl, **k: befehle.append(befehl))
    return befehle


def test_disktool_starten(fenster, projekt, monkeypatch, gestartet):
    monkeypatch.setattr(fenster.builder, 'find_disktool_app', lambda: None)
    fenster.act_disktool.trigger()
    assert not gestartet and 'k1520emu' in fenster.info_bar.text()

    monkeypatch.setattr(fenster.builder, 'find_disktool_app', lambda: ['python', 'main.py'])
    fenster.act_disktool.trigger()
    (projekt / 'build').mkdir(exist_ok=True)
    image = projekt / 'build' / 'cpadisk.img'
    image.write_bytes(b'')
    fenster.act_disktool.trigger()
    assert gestartet == [['python', 'main.py'], ['python', 'main.py', str(image)]]


def test_alte_diskettenprogramme(fenster, monkeypatch, gestartet):
    monkeypatch.setattr('app.ui.main_window.importlib.util.find_spec', lambda n: None)
    fenster.act_readdisk.trigger()
    assert not gestartet and 'tkinter' in fenster.info_bar.text()
    monkeypatch.setattr('app.ui.main_window.importlib.util.find_spec', lambda n: object())
    fenster.act_readdisk.trigger()
    fenster.act_writedisk.trigger()
    assert [b[1].rsplit('tools')[-1][1:] for b in gestartet] == ['readDiskUI.py', 'writeDiskUI.py']


# ── Protokoll und Meldungsstreifen ──────────────────────────────────────────

def test_protokoll_faerbt_und_filtert_steuerzeichen(fenster):
    fenster.log_leeren()
    fenster.log('[FEHLER] rot\x08')
    fenster.log('normal')
    block = fenster.log_dock.text.document().begin()
    farbe = block.begin().fragment().charFormat().foreground().color()
    assert farbe == QColor('#d0453f')
    assert fenster.log_dock.inhalt() == '[FEHLER] rot\nnormal'


def test_protokoll_rollt_nur_mit_wenn_man_unten_steht(fenster, qt_app):
    for i in range(300):
        fenster.log(f'Zeile {i}')
    qt_app.processEvents()
    leiste = fenster.log_dock.text.verticalScrollBar()
    assert leiste.value() == leiste.maximum() > 0
    leiste.setValue(5)
    fenster.log('noch eine')
    qt_app.processEvents()
    assert leiste.value() == 5


def test_meldungsstreifen_schliessen(fenster):
    from PySide6.QtWidgets import QToolButton
    fenster.info_bar.zeige('Hallo', 'warnung')
    assert fenster.info_bar.isVisible()
    QTest.mouseClick(fenster.info_bar.findChild(QToolButton), Qt.LeftButton)
    assert not fenster.info_bar.isVisible() and fenster.info_bar.text() == ''


# ── Fenster ─────────────────────────────────────────────────────────────────

def test_fenster_merkt_sich_groesse_und_protokoll(fenster_bauer, qt_app):
    erstes = fenster_bauer()
    erstes.resize(1000, 700)
    erstes.log_dock.hide()
    qt_app.processEvents()
    erstes.close()
    zweites = fenster_bauer()
    # Nur die Höhe: der Ersatzbildschirm (800x800) ist schmaler als das Fenster.
    assert zweites.height() == 700
    assert not zweites.log_dock.isVisible()


@pytest.mark.parametrize('antwort, offen', [(QMessageBox.No, True), (QMessageBox.Yes, False)])
def test_schliessen_waehrend_des_baus_fragt_nach(fenster, monkeypatch, antwort, offen):
    monkeypatch.setattr(QMessageBox, 'question', lambda *a, **k: antwort)
    fenster.baut = True
    fenster.close()
    assert fenster.isVisible() == offen


def test_programmstart(projekt, tmp_path):
    """cpa_workbench.py als eigener Prozess: Fenster auf, Strg+C, sauber zu Ende."""
    import os
    import signal
    import subprocess
    import sys
    import time
    if os.name == 'nt':
        pytest.skip('Strg+C an einen Prozess gibt es so nur unter Unix')
    p = subprocess.Popen([sys.executable, projekt / 'cpa_workbench.py'], stderr=subprocess.PIPE,
                         env=dict(os.environ, XDG_CONFIG_HOME=str(tmp_path)), text=True)
    ende = time.monotonic() + 20
    while not (projekt / '.config').exists() and p.poll() is None and time.monotonic() < ende:
        time.sleep(0.1)
    time.sleep(1.5)
    p.send_signal(signal.SIGINT)
    assert p.wait(10) == 0, p.stderr.read()


# ── Bauen ───────────────────────────────────────────────────────────────────

@pytest.mark.bau
def test_bauen_ueber_das_kuerzel(fenster, projekt, warte):
    fenster.variante_waehlen('bc_a5120')
    waehle(fenster.build_view, 'BUILD_TARGET_DISKIMAGE')
    fenster.activateWindow()
    QTest.keyClick(fenster, Qt.Key_B, Qt.ControlModifier)
    assert fenster.baut and not fenster.act_bauen.isEnabled() and not fenster.reiter.isEnabled()
    warte(lambda: not fenster.baut)
    assert fenster.info_bar.stufe == 'erfolg', fenster.log_dock.inhalt()[-2000:]
    assert (projekt / 'build' / 'cpadisk.img').stat().st_size == 813824
    assert fenster.act_bauen.isEnabled() and fenster.reiter.isEnabled()
    fenster.act_clean.trigger()
    assert not (projekt / 'build' / 'cpadisk.img').exists()


CCP = 'tools/rekonstruktion/src/ccp89.mac'
BIOS = 'src/bc_a5120/bios.mac'


@pytest.mark.bau
@pytest.mark.parametrize('datei, aendern, meldung', [
    (CCP, lambda b: b'\tld\ta,gibtsnicht\r\n' + b, 'ccp89.mac'),
    (CCP, lambda b: b.replace(b'\r\n', b'\n'), 'CRLF'),
    (BIOS, lambda b: b'\tld\ta,gibtsnicht\r\n' + b, 'bios.mac'),
], ids=['ccp', 'ccp-lf', 'bios'])
def test_fehler_im_bau_wird_gezeigt(fenster, projekt, warte, datei, aendern, meldung):
    fenster.variante_waehlen('bc_a5120')
    quelle = projekt / datei
    quelle.write_bytes(aendern(quelle.read_bytes()))
    fenster.act_bauen.trigger()
    warte(lambda: not fenster.baut)
    assert fenster.info_bar.stufe == 'fehler' and meldung in fenster.info_bar.text()
    assert fenster.act_bauen.isEnabled()
