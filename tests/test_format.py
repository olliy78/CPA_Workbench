"""FORMAT.COM (src/_cpa/format): Bau, Startdisketten und alle Formate, im Emulator auf leeren Disketten."""

import json
import os
import re
import subprocess

import pytest
from conftest import PROJEKT, bau_config
from cpa_builder import CPABuilder
from test_bau_und_boot import MASCHINEN, je_variante

RECHNER = ['cpa_a5120', 'cpa_pc1715', 'cpa_k8915', 'cpa_prg710']
FERTIG = 'WARTE AUF Noch eine Diskette'
SYSTEM = 'WARTE AUF anderer Dateiname'                    # Liste der Systeme steht
BEREIT = 'WARTE AUF Ihr Inhalt wird'                      # Format gewählt, System geladen


def dialog(*antworten):
    """Befehl für emulator_lauf.py; einzelne Zeichen tippt es ohne ENTER, das folgt darum eigens."""
    return '|'.join(['format', *(teil for a in antworten for teil in ([a, ''] if len(a) == 1 else [a])),
                     FERTIG, 'n', '', 'n', ''])


def starte(image, maschine, *befehle, laufwerke=('K5601', 'K5601'), leer=None):
    """Diskette booten, Befehle eintippen; `leer` = Datei für die unformatierte Diskette in B:."""
    emulator = CPABuilder(str(PROJEKT), log_callback=lambda _: None).find_disktool_app()
    if emulator is None:
        pytest.skip('k1520emu nicht gefunden (../a5120emu oder $K1520_HOME)')
    python, haupt = emulator
    umgebung = dict(os.environ, CPA_EMU_PAUSE='4000000', CPA_EMU_AUSBAU=json.dumps({'drive_types': list(laufwerke)}))
    if leer:
        umgebung['CPA_EMU_LEER'] = str(leer)
    lauf = subprocess.run(
        [python, PROJEKT / 'tests' / 'emulator_lauf.py', os.path.dirname(os.path.dirname(os.path.dirname(haupt))),
         maschine, 'cpa780' if maschine == 'a5120' else 'cpa800', image, *befehle],
        capture_output=True, text=True, timeout=400, env=umgebung)
    assert lauf.returncode == 0, lauf.stderr[-3000:]
    return json.loads(lauf.stdout)


def baue(projekt, variante, werte):
    quelle = projekt / 'src' / variante / 'setup.mac'
    text = quelle.read_bytes()
    for name, wert in werte.items():
        text, anzahl = re.subn(rb'(?im)^(%s[ \t]+equ[ \t]+)\w+' % name.encode(), rb'\g<1>%d' % wert, text)
        assert anzahl == 1, name
    quelle.write_bytes(text)
    CPABuilder(str(projekt), log_callback=lambda _: None).build('diskimagehfe', bau_config(variante))


def kopie(projekt, ziel):
    ziel.write_bytes((projekt / 'ergebnis' / 'cpadisk.hfe').read_bytes())     # der Emulator schreibt darauf
    return ziel


def disktool(projekt, *args):
    """Mit Formatkatalog: Ohne ihn erkennt das Werkzeug das Format des PC 1715 nicht."""
    return subprocess.run([projekt / 'tools' / ('k1520disktool.exe' if os.name == 'nt' else 'k1520disktool'), *args],
                          capture_output=True, text=True,
                          env=dict(os.environ, K1520_FORMATS=str(projekt / 'tools' / 'formats.yaml')))


def messe(projekt, image):
    lauf = disktool(projekt, 'measure', image)            # Rückgabewert 2: kein bekanntes Format
    assert 'Gemessen:' in lauf.stdout, lauf.stdout + lauf.stderr
    return lauf.stdout


def pruefe(projekt, image, *formate):
    gemessen = messe(projekt, image)
    assert any(f in gemessen.split('Passt zu:')[-1] for f in formate), gemessen
    ergebnis = disktool(projekt, 'check', image, '--full').stdout
    assert ergebnis.strip().endswith('ohne Befund'), ergebnis


@pytest.mark.bau
@je_variante(RECHNER)
def test_format_liegt_auf_der_diskette(gebaut, variante, tmp_path):
    projekt, _ = gebaut(variante)
    lauf = disktool(projekt, 'get', projekt / 'ergebnis' / 'cpadisk.hfe', 'FORMAT.COM', '--to', tmp_path)
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    datei, = tmp_path.iterdir()
    erwartet = (projekt / 'ergebnis' / 'format' / 'format.com').read_bytes()
    assert datei.read_bytes()[:len(erwartet)] == erwartet


@pytest.mark.boot
@pytest.mark.parametrize('variante, maschine', [('cpa_k8915', 'k8915'), ('cpa_k8915', 'k8915-g2'),
                                                ('cpa_prg710', 'prg710-1'), ('cpa_pc1715', 'pc1715')])
def test_startdiskette(gebaut, variante, maschine, tmp_path):
    """Startdiskette mit dem laufenden System erzeugen und davon starten."""
    projekt, _ = gebaut(variante)
    neu = tmp_path / 'neu.hfe'
    schirm = starte(kopie(projekt, tmp_path / 'a.hfe'), maschine,
                    dialog('b', '', 'j', SYSTEM, '', '', BEREIT, ''), leer=neu)[-1]
    assert 'Die Diskette ist fertig.' in schirm, schirm
    pruefe(projekt, neu, 'ds80_5x1024')
    schirm = starte(neu, maschine, 'dir')[-1]
    assert re.search(r'A: @OS +COM', schirm.upper()), schirm


@pytest.mark.boot
@pytest.mark.parametrize('maschine, werte, laufwerk, format_', [
    ('prg710', {'tast': 9}, 'K5601', 'ds80_5x1024'),
    ('a5120', {'diskB': 11580}, 'K5601', 'ds80_3t26x128-5x1024'),
    ('a5120', {'diskB': 10580}, 'K5600.20', 'ss80_2t26x128-5x1024'),
    ('a5120', {'diskB': 10540}, 'K5600.10', 'ss40_2t26x128-5x1024')])
def test_startdiskette_mit_anderer_einstellung(projekt, maschine, werte, laufwerk, format_, tmp_path):
    """Auf die Diskette kommt nicht das laufende System, sondern eines, das dieses Laufwerk als A: kennt."""
    baue(projekt, 'cpa_' + maschine, {'diskA': werte.get('diskB', 11580)} | {k: v for k, v in werte.items() if k != 'diskB'})
    system = tmp_path / 'OSNEU.COM'
    system.write_bytes((projekt / 'build' / '@os.com').read_bytes())
    baue(projekt, 'cpa_' + maschine, {'diskA': 11580, 'monitor': 1, **werte})
    lauf = disktool(projekt, 'put', projekt / 'build' / 'cpadisk.hfe', system, '--no-backup')
    assert lauf.returncode == 0, lauf.stdout + lauf.stderr
    neu = tmp_path / 'neu.hfe'
    schirm = starte(projekt / 'build' / 'cpadisk.hfe', maschine, dialog('b', '', 'j', SYSTEM, '2', '', BEREIT, ''),
                    laufwerke=('K5601', laufwerk), leer=neu)[-1]
    assert 'Die Diskette ist fertig.' in schirm, schirm
    pruefe(projekt, neu, format_)
    schirm = starte(neu, maschine, 'dir', laufwerke=(laufwerk, 'K5601'))[-1]
    assert re.search(r'A: @OS +COM', schirm.upper()), schirm


#: Typ des Laufwerks im Dialog → Laufwerk des Emulators, Formate in der Reihenfolge des Dialogs
FORMATE = {
    '1': ('K5600.10', ['ss40_5x1024', 'ss40_2t26x128-5x1024', 'ss40_16x256', 'ss40_26x128', 'ss40_9x512']),
    '2': ('K5601', ['ds40_5x1024', 'ds40_16x256', 'ds40_26x128', 'ds40_9x512']),
    '3': ('K5600.20', ['ss80_5x1024', 'ss80_2t26x128-5x1024', 'ss80_16x256', 'ss80_26x128', 'ss80_9x512']),
    '4': ('K5601', ['ds80_3t26x128-5x1024', 'ds80_5x1024', 'ds80_5x1024', 'ds80_16x256', 'ds80_26x128', 'ds80_9x512']),
}


@pytest.mark.kombi
@pytest.mark.parametrize('variante', ['cpa_a5120', 'cpa_k8915'])         # beide Arten des Diskettenzugriffs
@pytest.mark.parametrize('typ, nummer', [(t, n) for t, (_, f) in FORMATE.items() for n in range(len(f))])
def test_alle_formate(gebaut, variante, typ, nummer, tmp_path):
    """Laufwerkstyp vom Anwender, danach jedes Format der Liste."""
    projekt, _ = gebaut(variante)
    laufwerk, formate = FORMATE[typ]
    if variante == 'cpa_k8915' and typ == '4':            # dort steht das eigene Format vorn
        formate = [formate[1], formate[2], formate[0], *formate[3:]]
    startfaehig = typ in ('1', '3', '4') if variante == 'cpa_a5120' else typ == '4'
    neu = tmp_path / 'neu.hfe'
    schirm = starte(kopie(projekt, tmp_path / 'a.hfe'), MASCHINEN[variante][0],
                    dialog('b', 'a', typ, *(['n'] if startfaehig else []), str(nummer + 1), ''), laufwerke=('K5601', laufwerk), leer=neu)[-1]
    assert 'Die Diskette ist fertig.' in schirm, schirm
    pruefe(projekt, neu, formate[nummer])


@pytest.mark.boot
def test_schreibt_nicht_auf_das_falsche_laufwerk(gebaut, tmp_path):
    """RAM-Floppy und fehlende Laufwerke werden abgewiesen, ^C beendet ohne Schreiben."""
    projekt, _ = gebaut('cpa_k8915')
    neu = tmp_path / 'neu.hfe'
    schirm = starte(kopie(projekt, tmp_path / 'a.hfe'), 'k8915', 'format|p||b|||n|||^C', leer=neu)[-1]
    assert 'Das ist kein Diskettenlaufwerk.' in schirm, schirm
    assert schirm.rstrip().endswith('A>'), schirm
    assert 'unformatiert' in messe(projekt, neu)


@pytest.mark.boot
def test_abbruch_mitten_im_formatieren(gebaut, tmp_path):
    projekt, _ = gebaut('cpa_k8915')
    neu = tmp_path / 'neu.hfe'
    schirm = starte(kopie(projekt, tmp_path / 'a.hfe'), 'k8915',
                    'format|b|||n||||WARTE AUF Spur 03|^C|WARTE AUF Noch eine|n||n|', leer=neu)[-1]
    assert 'Die Diskette ist nicht brauchbar.' in schirm, schirm


@pytest.mark.boot
@pytest.mark.parametrize('maschine, variante', [('k8915', 'cpa_k8915'), ('a5120', 'cpa_a5120')])
@pytest.mark.parametrize('schutz, meldung', [('', 'Laufwerk nicht bereit.'),
                                             ('SCHUTZ', 'Die Diskette ist schreibgeschuetzt.')])
def test_diskette_fehlt_oder_ist_geschuetzt(gebaut, tmp_path, maschine, variante, schutz, meldung, monkeypatch):
    projekt, _ = gebaut(variante)
    if schutz:
        monkeypatch.setenv('CPA_EMU_GESCHUETZT', '1')
    leer = tmp_path / 'neu.hfe' if schutz else None
    # Typ 4 von Hand: Der A5120 hat laut BIOS ein einseitiges Laufwerk B:
    schirm = starte(kopie(projekt, tmp_path / 'a.hfe'), maschine,
                    'format|b||a||4||n||||WARTE AUF Noch eine|n||n|', leer=leer)[-1]
    assert meldung in schirm, schirm
