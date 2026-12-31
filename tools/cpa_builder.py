#!/usr/bin/env python3
# Copyright (c) 2026 Olaf Krieger
# SPDX-License-Identifier: MIT
"""
cpa_builder.py - Build-Engine für das CP/A Betriebssystem

Dieses Modul bildet den Kern des Build-Systems und ersetzt sämtliche Makefiles
durch reines Python. Es steuert den gesamten Build-Prozess:

  - Assemblierung der Z80-Quellen mit M80 (via cparun CP/M-Emulator)
  - Linken der erzeugten ERL-Module mit LINKMT zu @OS.COM
  - Erzeugung von Diskettenimages (IMG und HFE) mit dem k1520DiskTool
  - Konvertierung ins SCP-Format (via Greaseweazle)
  - Schreiben auf physikalische Diskettenlaufwerke (k1520emu, ersatzweise Greaseweazle gw)

Die Build-Engine arbeitet plattformübergreifend:
  - Linux: M80/LINKMT werden über cparun (eigener CP/M-Emulator) ausgeführt
  - Windows: M80/LINKMT laufen über cparun.exe

Die Klasse CPABuilder wird von der GUI (cpa_workbench.py) instanziiert und
über einen Log-Callback mit der Oberfläche verbunden.

Autor:   Olaf Krieger
Lizenz:  MIT (siehe LICENSE)
"""

import os
import re
import sys
import glob
import json
import shutil
import platform
import subprocess
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cpa_regeln                                                               # noqa: E402
from cpa_kconfig_parser import parse_kconfig                                    # noqa: E402
from gw_suche import finde_gw                                                   # noqa: E402


# ============================================================================
# CPABuilder - Zentrale Build-Engine
# ============================================================================

class CPABuilder:
    """Build-Engine für das CP/A Betriebssystem.

    Verwaltet den gesamten Build-Prozess von der Assemblierung über
    das Linken bis zur Image-Erzeugung. Alle Pfade werden relativ zum
    Projektverzeichnis verwaltet; absolute Pfade werden nur für
    Datei-I/O-Operationen (open, copy, exists) verwendet.
    """

    # Verzeichnis-Konstanten (relativ zum Projektverzeichnis)
    BUILD_DIR = 'build'               # Ausgabeverzeichnis für Build-Artefakte
    ADDITIONS_DIR = 'additions'        # Zusätzliche Dateien für die Diskette
    TOOLS_DIR = 'tools'                # cparun, k1520disktool, m80.com, linkmt.com
    CFG_FILE = 'cpaFormates.cfg'       # Greaseweazle-Formatdefinitionen (SCP und gw write)

    # Diskettentypen: Name in cpaFormates.cfg, Dateisystem des k1520DiskTool, Beschreibung.
    DISK_780K = ('cpa780', 'cpa_ds80_5x1024_boot', '780K (A5120)')
    DISK_800K = ('cpa800', 'cpa1715_ds80_5x1024_boot', '800K (PC 1715)')
    DISK_K8915 = ('cpa800', 'scpx8915_ds80_5x1024_boot', '780K (K8915, PRG 710)')

    # Umgebungsvariable: Wurzel einer k1520emu-Installation oder ihres Quellbaums.
    # Benutzt wird sie nur zum Beschreiben echter Disketten (sonst uebernimmt das gw);
    # Images baut das mitgelieferte tools/k1520disktool.
    K1520_HOME_ENV = 'K1520_HOME'

    # Bootsektor-Quellen (nach tools/bootsec verschoben)
    BOOTSEC_SRC_DIR = os.path.join('tools', 'bootsec', 'src')
    BOOTSEC_PREBUILT_FIXED = os.path.join('prebuilt', 'bc_a5120', 'bootsec.bin')
    # Varianten mit EIGENEM Bootkopf.  Der PC 1715 bootet nicht mit dem SYL-Lader des
    # A5120: sein Urlader (S502) erwartet das Wort F003H am Anfang von Spur 0 Sektor 1
    # (prebuilt/pc_1715/bootsec.bin, 128 B, enthaelt zugleich den Verzeichniseintrag @OS.COM).
    # Varianten mit eigenem Bootkopf -> Ordner in prebuilt/
    BOOTSEC_PER_VARIANT = {'pc_1715': 'pc_1715', 'cpa_pc1715': 'pc_1715'}
    # Ladeliste im Bootkopf des PC 1715 ab 0CH, je Eintrag Zieladresse (Wort), Anzahl Saetze zu
    # 128 B (Wort), Marke (FFH = letzter).  Der zweite Eintrag (ab 11H) laedt @OS.COM nach 3780H.
    PC1715_LADEEINTRAG = 0x11
    PC1715_LADEADRESSE = 0x3780
    # Varianten fuer den K8915.  Das Lade-ROM holt die ersten beiden Zylinder (20 KB) am Stueck
    # nach K8915_LADEADRESSE; davor steht ein Kopf von 16 Byte.  Siehe _bootabbild_k8915.
    K8915_VARIANTEN = ('cpa_k8915',)
    K8915_LADEADRESSE = 0x6000
    K8915_SYSTEMSPUREN = 2 * 10 * 1024
    # PRG 710 und 710-1: gleiches Diskettenformat, eigener Bootsektor.  Siehe _bootabbild_prg710.
    PRG710_VARIANTEN = ('cpa_prg710',)
    # Varianten, deren Kconfig.system hauptsaechlich eine ANDERE Datei patcht (GIDE-CP/A:
    # die Einstellungen stehen in setup.mac, assembliert wird bios.mac, das setup.mac einbindet).
    MAIN_SOURCE_OVERRIDE = {'gide_a5120': 'bios'}
    # Gemeinsame Quellen aller Rechner.  Varianten cpa_<rechner> bestehen nur aus ihrer setup.mac
    # und dem, was sonst kein Rechner braucht; alles andere kommt aus den Unterordnern von
    # BASIS_DIR.  Ordner mit _ am Anfang sind keine Variante.  Siehe doc/gemeinsame_quellen.md.
    BASIS_DIR = os.path.join('src', '_cpa')
    BASIS_VARIANTE = 'cpa_'
    # Zusatzdateien fuer die Diskette aus additions/<andere Variante>
    ADDITIONS_WIE = {'cpa_a5120': 'bc_a5120', 'cpa_pc1715': 'pc_1715'}
    # Unterordner src/<variante>/urlader/: Lade-ROM (EPROM) der Variante, wird als build/<name>.bin gebaut.
    URLADER_SUBDIR = 'urlader'
    # FORMAT.COM (src/_cpa/format): ein Quelltext, je Rechner gebaut.  Die Nummer steht auch in der
    # Kennung des Systems (bioskenn.mac), daran erkennt FORMAT Rechner und laufendes System.
    FORMAT_DIR = os.path.join('src', '_cpa', 'format')
    FORMAT_BUILD = os.path.join('build', 'format')
    RECHNER = {'cpa_a5120': 1, 'cpa_pc1715': 2, 'cpa_k8915': 3, 'cpa_prg710': 4}
    # cpa_a5120 mit einem Zusatz aus GIDE-CP/A: Werkzeuge und Lade-ROM liegen bei dieser Variante.
    ZUSATZ_VARIANTE = 'gide_a5120'
    # Quellen von CPABAS, CCP und BDOS je Variante (rekonstruiert, siehe
    # tools/rekonstruktion/README.md).  Sie werden bei jedem OS-Bau assembliert und ersetzen
    # das gleichnamige Modul aus prebuilt/.  Varianten ohne Eintrag linken prebuilt/ unveraendert;
    # prebuilt/ bleibt ausserdem die Referenz fuer tools/rekonstruktion/pruefen.py.
    REKO_DIR = os.path.join('tools', 'rekonstruktion', 'src')
    MODULE_SOURCES = {
        'bc_a5120': {'cpabas': os.path.join(REKO_DIR, 'cpbas51.mac'),
                     'ccp': os.path.join(REKO_DIR, 'ccp89.mac'),
                     'bdos': os.path.join(REKO_DIR, 'bdos88.mac')},
        # Vorlader wie cpbas51, laesst aber Laufwerk 4 (Start von der GIDE-Platte) durch.
        'cpa_a5120': {'cpabas': os.path.join('src', 'gide_a5120', 'cpabas.mac'),
                      'ccp': os.path.join(REKO_DIR, 'ccp89.mac'),
                      'bdos': os.path.join(REKO_DIR, 'bdos88.mac')},
        'cpa_pc1715': {'cpabas': os.path.join(REKO_DIR, 'cpbas17.mac'),
                       'ccp': os.path.join(REKO_DIR, 'ccp89.mac'),
                       'bdos': os.path.join(REKO_DIR, 'bdos88.mac')},
        'cpa_k8915': {'cpabas': os.path.join('src', 'cpa_k8915', 'lader', 'cpabas.mac'),
                      'ccp': os.path.join(REKO_DIR, 'ccp89.mac'),
                      'bdos': os.path.join(REKO_DIR, 'bdos88.mac')},
        'cpa_prg710': {'cpabas': os.path.join('src', 'cpa_prg710', 'lader', 'cpabas.mac'),
                       'ccp': os.path.join(REKO_DIR, 'ccp89.mac'),
                       'bdos': os.path.join(REKO_DIR, 'bdos88.mac')},
        'gide_a5120': {'cpabas': os.path.join('src', 'gide_a5120', 'cpabas.mac'),
                       'ccp': os.path.join(REKO_DIR, 'ccp89.mac'),
                       'bdos': os.path.join(REKO_DIR, 'bdos88.mac')},
        'pc_1715': {'cpabas': os.path.join(REKO_DIR, 'cpbas17.mac'),
                    'ccp': os.path.join(REKO_DIR, 'ccp87.mac'),
                    'bdos': os.path.join(REKO_DIR, 'bdos86.mac')},
        'bc_a5120_920615': {'cpabas': os.path.join(REKO_DIR, 'cpbas51.mac'),
                           'ccp': os.path.join(REKO_DIR, 'ccp87.mac'),
                           'bdos': os.path.join(REKO_DIR, 'bdos86.mac')},
    }

    def __init__(self, project_dir, log_callback=None):
        """
        Args:
            project_dir: Absoluter Pfad zum Projektverzeichnis
            log_callback: Optionale Funktion für Log-Ausgaben (z.B. GUI-Log)
        """
        self.project_dir = project_dir
        self.log_callback = log_callback or (lambda msg: print(msg))
        self._setup_platform()

    def _setup_platform(self):
        """Plattformspezifische Pfade und Kommandos ermitteln.

        M80/LINKMT werden über cparun (eigener CP/M-Emulator) ausgeführt.
        Diskettenimages baut das k1520DiskTool (tools/k1520disktool).
        """
        is_linux = platform.system() == 'Linux'

        if is_linux:
            self.cparun = os.path.join('tools', 'cparun')
            self.disktool = os.path.join('tools', 'k1520disktool')
        else:
            self.cparun = os.path.join('tools', 'cparun.exe')
            self.disktool = os.path.join('tools', 'k1520disktool.exe')

        self.gw_cmd = None  # Wird bei Bedarf durch _ensure_gw() gesetzt

    def _ensure_gw(self):
        """self.gw_cmd setzen; RuntimeError, wenn Greaseweazle nicht installiert ist."""
        if not self.gw_cmd:
            self.gw_cmd = finde_gw(self.project_dir)
            self.log(f"[INFO] Greaseweazle gefunden: {self.gw_cmd}")

    def log(self, msg):
        """Log-Nachricht ausgeben."""
        self.log_callback(msg)

    def _run(self, cmd, cwd=None, check=True, timeout=120, env=None):
        """Externen Befehl ausführen, Ausgabe loggen und optional Fehler werfen.

        Args:
            cmd: Befehl als Liste (z.B. ['tools/cparun', 'm80', ...])
                 cparun-Aufrufe benötigen kein '-dir'-Argument mehr – das
                 Arbeitsverzeichnis wird über den cwd-Parameter gesetzt.
            cwd: Arbeitsverzeichnis (Standard: self.project_dir)
            check: Bei True wird bei Rückgabewert != 0 ein RuntimeError geworfen
            timeout: Timeout in Sekunden (Standard: 120, None = kein Timeout)
            env: Umgebung des Befehls (Standard: die eigene)
        Returns:
            subprocess.CompletedProcess Objekt mit stdout/stderr
        """
        cwd = cwd or self.project_dir
        self.log(f"  > {' '.join(cmd)}")
        try:
            result = subprocess.run(
                cmd, cwd=cwd, env=env, capture_output=True, text=True,
                timeout=timeout, errors='replace'
            )
            if result.stdout.strip():
                for line in result.stdout.strip().splitlines():
                    self.log(f"    {line}")
            if result.stderr.strip():
                for line in result.stderr.strip().splitlines():
                    self.log(f"    {line}")
            if check and result.returncode != 0:
                raise RuntimeError(
                    f"Befehl fehlgeschlagen (exit {result.returncode}): {' '.join(cmd)}"
                )
            return result
        except FileNotFoundError:
            raise RuntimeError(f"Programm nicht gefunden: {cmd[0]}")
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"Timeout nach {timeout}s: {' '.join(cmd)}")

    # -----------------------------------------------------------------------
    # Konfigurationsdatei - .config im Kconfig-Format lesen/schreiben
    # -----------------------------------------------------------------------

    @staticmethod
    def load_config(config_path):
        """Konfigurationsdatei (.config) lesen und als Dict zurückgeben.

        Erkennt zwei Formate:
        - CONFIG_KEY=value (aktive Option, bei Strings mit Anführungszeichen)
        - # CONFIG_KEY is not set (deaktivierte Option)
        """
        config = {}
        if not os.path.exists(config_path):
            return config
        with open(config_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                m = re.match(r'^(CONFIG_\w+)=(.+)$', line)
                if m:
                    key, val = m.group(1), m.group(2)
                    if val.startswith('"') and val.endswith('"'):
                        val = val[1:-1]
                    config[key] = val
                    continue
                m = re.match(r'^# (CONFIG_\w+) is not set$', line)
                if m:
                    config[m.group(1)] = None
        return config

    @staticmethod
    def save_config(config, config_path):
        """Config-Dict als .config-Datei schreiben.

        Sortierung: VARIANT_ zuerst, dann SYSTEM_, dann BUILD_, dann Rest.
        Werte None werden als '# CONFIG_KEY is not set' geschrieben.
        """
        # Sortierung: VARIANT zuerst (Variante), dann SYSTEM, dann BUILD, dann Rest
        def sort_key(key):
            if 'VARIANT_' in key:
                return (0, key)
            if 'SYSTEM_' in key:
                return (1, key)
            if 'BUILD_' in key:
                return (2, key)
            return (3, key)

        with open(config_path, 'w', encoding='utf-8') as f:
            for key in sorted(config.keys(), key=sort_key):
                val = config[key]
                if val is None:
                    f.write(f"# {key} is not set\n")
                elif val == 'y' or val == 'n':
                    f.write(f"{key}={val}\n")
                else:
                    f.write(f'{key}="{val}"\n')

    # -----------------------------------------------------------------------
    # Systemvariante - Erkennung und Auswahl
    # -----------------------------------------------------------------------

    def get_variant(self, config):
        """Gewählte Systemvariante aus Config-Dict ermitteln (z.B. 'bc_a5120')."""
        for key, val in config.items():
            if key.startswith('CONFIG_VARIANT_') and val == 'y':
                return key[len('CONFIG_VARIANT_'):]
        return None

    def get_available_variants(self):
        """Alle verfügbaren Systemvarianten aus dem src/-Verzeichnis ermitteln.

        Jedes Unterverzeichnis in src/ ist eine Variante. Optional kann
        eine about.txt-Datei eine kurze Beschreibung enthalten.

        Returns:
            list: Liste von (name, about_text) Tupeln
        """
        src_dir = os.path.join(self.project_dir, 'src')
        variants = []
        if not os.path.isdir(src_dir):
            return variants
        for name in sorted(os.listdir(src_dir)):
            path = os.path.join(src_dir, name)
            if os.path.isdir(path) and not name.startswith('_'):
                about = ''
                about_path = os.path.join(path, 'about.txt')
                if os.path.isfile(about_path):
                    with open(about_path, 'r', encoding='utf-8', errors='replace') as f:
                        about = f.read().strip()
                variants.append((name, about))
        return variants

    # -----------------------------------------------------------------------
    # Quell-Erkennung - Haupt-Assembler-Datei identifizieren (bios/biop)
    # -----------------------------------------------------------------------

    def detect_main_source(self, variant):
        """Haupt-Assemblerdatei für eine Variante erkennen (z.B. 'bios' oder 'biop').

        Methode 1: Kconfig.system parsen - die häufigste source=-Datei ist die Hauptdatei.
        Methode 2: Dateisystem prüfen - biop.mac hat Priorität vor bios.mac.
        """
        if variant in self.MAIN_SOURCE_OVERRIDE:
            return self.MAIN_SOURCE_OVERRIDE[variant]
        if variant.startswith(self.BASIS_VARIANTE):
            return 'bios'
        # Methode 1: Kconfig.system parsen und häufigste source=-Datei suchen
        kconfig_path = os.path.join(
            self.project_dir, 'config', variant, 'Kconfig.system'
        )
        if os.path.isfile(kconfig_path):
            sources = {}
            with open(kconfig_path, 'r', encoding='utf-8') as f:
                for line in f:
                    m = re.search(r'source=(\S+)', line.strip())
                    if m:
                        src = m.group(1)
                        sources[src] = sources.get(src, 0) + 1
            if sources:
                # Häufigste Quelldatei ist die Hauptdatei
                main_src = max(sources, key=sources.get)
                return os.path.splitext(main_src)[0].lower()

        # Methode 2: Dateisystem durchsuchen (case-insensitive, biop vor bios)
        src_dir = os.path.join(self.project_dir, 'src', variant)
        if os.path.isdir(src_dir):
            files_lower = {f.lower(): f for f in os.listdir(src_dir)}
            # biop hat Priorität vor bios
            for target in ['biop.mac', 'bios.mac']:
                if target in files_lower:
                    return target.replace('.mac', '')
        return None

    # -----------------------------------------------------------------------
    # Build-Pfade und Diskettenformat
    # -----------------------------------------------------------------------

    def _abs(self, rel_path):
        """Relativen Pfad in absoluten Pfad umwandeln (für Datei-I/O-Operationen)."""
        return os.path.join(self.project_dir, rel_path)

    def _paths(self, variant):
        """Alle relevanten Build-Pfade für eine Variante ermitteln.

        Gibt ein Dict mit relativen Pfaden zurück (relativ zum Projektverzeichnis).
        Für Datei-I/O muss self._abs() verwendet werden.
        """
        return {
            'build_dir': self.BUILD_DIR,
            'src_dir': os.path.join('src', variant),
            'src_common': 'src',
            # Unterordner der gemeinsamen Quellen, leer bei eigenstaendigen Varianten
            'src_basis': ([os.path.relpath(p, self.project_dir) for p in
                           sorted(glob.glob(os.path.join(self._abs(self.BASIS_DIR), '*', '')))
                           if os.path.relpath(p, self.project_dir) != self.FORMAT_DIR]
                          if variant.startswith(self.BASIS_VARIANTE) else []),
            'prebuilt_dir': os.path.join('prebuilt', variant),
            'config_dir': os.path.join('config', variant),
            'additions_dir': self.ADDITIONS_DIR,
            'tools_dir': self.TOOLS_DIR,
            'module_sources': self.MODULE_SOURCES.get(variant, {}),
            'os_target': os.path.join(self.BUILD_DIR, '@os.com'),
            # Fuer Diskettenbau die feste Prebuilt-Version verwenden (A5120-SYL-Lader),
            # ausser die Variante hat einen eigenen Bootkopf (BOOTSEC_PER_VARIANT).
            'bootsector': (os.path.join('prebuilt', self.BOOTSEC_PER_VARIANT[variant], 'bootsec.bin')
                           if variant in self.BOOTSEC_PER_VARIANT
                           else self.BOOTSEC_PREBUILT_FIXED),
            'bootsector_prebuilt': os.path.join('prebuilt', variant, 'bootsec.bin'),
        }

    # --- Disk-Format ---

    def _get_disk_format(self, config):
        """Diskettentyp aus der Konfiguration ermitteln (einer der DISK_...-Werte).

        Der Typ muss zum Bootkopf der Variante passen: der PC 1715 bootet nur von 800K
        (Bootkopf im Verzeichnis), A5120, K8915 und PRG 710 nur mit ihrem Lader in den Systemspuren.
        """
        typ = next((t for name, t in (('800K', self.DISK_800K), ('K8915', self.DISK_K8915))
                    if config.get(f'CONFIG_BUILD_DISKTYPE_{name}') == 'y'), self.DISK_780K)
        variant = self.get_variant(config)
        soll = (self.DISK_800K if variant in self.BOOTSEC_PER_VARIANT
                else self.DISK_K8915 if variant in self.K8915_VARIANTEN + self.PRG710_VARIANTEN
                else self.DISK_780K)
        if typ != soll:
            raise RuntimeError(
                f"Diskettentyp {typ[2]} passt nicht zur Variante '{variant}': die Diskette waere "
                f"nicht bootfaehig. Bitte in den Build-Optionen {soll[2]} waehlen.")
        return typ

    # -----------------------------------------------------------------------
    # Bootsektor bauen - bootsec.bin ueber externes Skript erzeugen
    # -----------------------------------------------------------------------

    # Pfad zum Build-Skript (relativ zum Projektverzeichnis)
    BOOTSEC_BUILD_SCRIPT = os.path.join('tools', 'bootsec', 'build.py')

    def build_bootsec(self, config):
        """Bootsektor ueber tools/bootsec/build.py bauen.

        Das Build-Skript erzeugt bootsec.bin und aktualisiert
        prebuilt/bc_a5120/bootsec.bin.
        """
        variant = self.get_variant(config)
        if not variant:
            raise RuntimeError("Keine Systemvariante gewaehlt!")

        paths = self._paths(variant)
        build_abs = self._abs(paths['build_dir'])
        os.makedirs(build_abs, exist_ok=True)

        bootsec_out = self.BOOTSEC_PREBUILT_FIXED

        # Pruefen ob Quelldateien vorhanden sind
        src_dir = self._abs(self.BOOTSEC_SRC_DIR)
        has_sources = os.path.isdir(src_dir) and any(
            f.endswith('.mac') and f != 'bootsec.mac'
            for f in os.listdir(src_dir)
        )

        # --- Wenn keine Quellen vorhanden: ohne Build zurück ---
        if not has_sources:
            if os.path.isfile(self._abs(bootsec_out)):
                self.log(f"[INFO] Bootsektor bereits vorhanden: {bootsec_out}")
            else:
                self.log("[WARNUNG] Kein Bootsektor verfuegbar (Quelle fehlt und prebuilt/bc_a5120/bootsec.bin nicht vorhanden)")
            return

        # --- Aus Quelle bauen (externes Skript) ---
        self.log("[STEP] Bootsektor aus Quelle assemblieren (build.py)")

        script = self._abs(self.BOOTSEC_BUILD_SCRIPT)
        cmd = [
            sys.executable, script,
            '--build-dir', build_abs,
            '--project-dir', self.project_dir,
        ]

        self._run(cmd, cwd=self.project_dir, check=True)

        # Ergebnis pruefen
        if os.path.isfile(self._abs(bootsec_out)):
            size = os.path.getsize(self._abs(bootsec_out))
            self.log(f"    Bootsektor erzeugt: {bootsec_out} ({size} Bytes)")
        else:
            raise RuntimeError("build.py hat keine bootsec.bin erzeugt!")

    # --- Prüfung der Systemkonfiguration ---

    def pruefe_system(self, config):
        """Mängel der Systemkonfiguration (cpa_regeln.py); leer ohne Systemwerte in config."""
        variant = self.get_variant(config)
        kconfig = self._abs(os.path.join('config', variant or '', 'Kconfig.system'))
        if not variant or not os.path.isfile(kconfig) or not any(
                k.startswith('CONFIG_SYSTEM_') for k in config):
            return []
        return cpa_regeln.pruefe(parse_kconfig(kconfig), config)

    # --- Patch-Integration ---

    def run_patch_mac(self, config_path, variant, mode):
        """patch_mac.py im Modus 'extract' oder 'patch' als Unterprozess aufrufen.

        'extract': Liest aktuelle Werte aus den .mac-Dateien in die .config.
        'patch': Schreibt .config-Werte in die .mac-Dateien zurück.
        """
        script = os.path.join(self.project_dir, 'tools', 'patch_mac.py')
        if not os.path.isfile(script):
            self.log(f"[WARNUNG] patch_mac.py nicht gefunden: {script}")
            return
        self.log(f"[INFO] patch_mac.py {mode} für {variant}")
        self._run([sys.executable, script, mode, config_path, variant])

    # --- Clean ---

    def clean(self):
        """Build-Verzeichnis vollständig löschen und leer neu anlegen."""
        build_dir = os.path.join(self.project_dir, self.BUILD_DIR)
        if os.path.isdir(build_dir):
            shutil.rmtree(build_dir)
        os.makedirs(build_dir, exist_ok=True)
        self.log("[INFO] Aufräumen abgeschlossen.")

    # -----------------------------------------------------------------------
    # OS bauen - Z80-Assemblierung und Linken zu @OS.COM
    # -----------------------------------------------------------------------

    def _os_is_up_to_date(self, paths, os_target):
        """Prüft ob @OS.COM noch aktuell ist (wie Make: Ziel vs. Quelldateien).

        Vergleicht den Timestamp von build/@os.com mit allen relevanten
        Quelldateien in src/ und prebuilt/. Gibt True zurück wenn @os.com
        neuer ist als alle Quelldateien – ein Neu-Build ist dann nicht nötig.

        Geprüfte Quelldateien:
          - src/*.mac             (gemeinsame Quellen)
          - src/<variant>/*.mac   (variantenspezifische Quellen)
          - prebuilt/<variant>/*.erl  (vorkompilierte Module)
          - Quellen aus MODULE_SOURCES (CPABAS, CCP, BDOS)
        """
        os_abs = self._abs(os_target)
        if not os.path.isfile(os_abs):
            return False
        os_mtime = os.path.getmtime(os_abs)

        source_patterns = [
            os.path.join(self._abs(paths['src_common']), '*.mac'),
            os.path.join(self._abs(paths['src_common']), '*.MAC'),
            os.path.join(self._abs(paths['src_dir']), '*.mac'),
            os.path.join(self._abs(paths['src_dir']), '*.MAC'),
            os.path.join(self._abs(paths['prebuilt_dir']), '*.erl'),
            os.path.join(self._abs(paths['prebuilt_dir']), '*.ERL'),
        ]
        source_patterns += [os.path.join(self._abs(p), '*.mac') for p in paths['src_basis']]
        source_patterns += [self._abs(src) for src in paths['module_sources'].values()]
        for pattern in source_patterns:
            for src_file in glob.glob(pattern):
                if os.path.getmtime(src_file) > os_mtime:
                    self.log(f"  [NEU] {os.path.relpath(src_file, self.project_dir)}")
                    return False
        return True

    def build_os(self, config):
        """Betriebssystem @OS.COM bauen.

        Entspricht dem 'os'-Target des originalen Makefiles.
        Ablauf in 7 Schritten:
        1. .mac-Quelldateien nach build/ kopieren (gemeinsam + variantenspezifisch)
        2. Vorkompilierte .erl-Module aus prebuilt/ kopieren
        3. Build-Tools (m80.com, linkmt.com) nach build/ kopieren und
           CPABAS, CCP, BDOS aus den Quellen assemblieren (MODULE_SOURCES)
        4. M80: Listing erzeugen (für /p:-Wert-Extraktion)
        5. M80: ERL-Datei assemblieren
        6. /p:-Wert extrahieren und mit LINKMT zu @OS.COM linken
        7. Temporäre Dateien aufräumen
        """
        variant = self.get_variant(config)
        if not variant:
            raise RuntimeError("Keine Systemvariante gewählt!")

        main_src = self.detect_main_source(variant)
        if not main_src:
            raise RuntimeError(
                f"Keine Haupt-Quelldatei (bios.mac/biop.mac) für Variante '{variant}' gefunden!"
            )

        paths = self._paths(variant)
        build_dir = paths['build_dir']
        build_abs = self._abs(build_dir)
        os.makedirs(build_abs, exist_ok=True)

        # M80-Listing (build/bios.prn) erzeugen, wenn in den Build-Optionen aktiviert
        make_listing = config.get('CONFIG_BUILD_LISTING') == 'y'
        listing_rel = os.path.join(build_dir, 'bios.prn')

        # Aktualitätsprüfung: Build nur wenn Quelldateien neuer als @os.com sind.
        # Fehlt das gewünschte Listing noch, wird trotzdem neu gebaut.
        if self._os_is_up_to_date(paths, paths['os_target']):
            if make_listing and not os.path.isfile(self._abs(listing_rel)):
                self.log("[INFO] @OS.COM ist aktuell, aber bios.prn fehlt – Build wird ausgeführt.")
            else:
                self.log("[INFO] @OS.COM ist aktuell – Build übersprungen.")
                if variant in self.RECHNER and not self._format_ist_aktuell(paths['bootsector']):
                    self.build_format(variant)
                return

        # STEP 1: .mac-Dateien kopieren:
        # Zuerst gemeinsame Quellen aus src/, dann variantenspezifische aus src/<variante>/
        # (variantenspezifische überschreiben bei Namensgleichheit die gemeinsamen)
        self.log("[STEP 1] Kopiere .mac-Dateien nach build/")
        for mac in glob.glob(os.path.join(self._abs(paths['src_common']), '*.mac')):
            shutil.copy2(mac, build_abs)
        self._kopiere_basis(paths['src_basis'], build_abs)
        for mac in glob.glob(os.path.join(self._abs(paths['src_dir']), '*.mac')):
            shutil.copy2(mac, build_abs)
        # Auch .MAC (Großbuchstaben) kopieren und in Kleinbuchstaben umbenennen
        for mac in glob.glob(os.path.join(self._abs(paths['src_dir']), '*.MAC')):
            dst = os.path.join(build_abs, os.path.basename(mac).lower())
            shutil.copy2(mac, dst)

        # STEP 2: Vorkompilierte ERL-Module aus prebuilt/ kopieren
        # (bdos.erl, ccp.erl, cpabas.erl werden in STEP 3 ersetzt, soweit Quellen vorliegen)
        self.log("[STEP 2] Kopiere ERL-Dateien aus prebuilt/")
        for erl in glob.glob(os.path.join(self._abs(paths['prebuilt_dir']), '*.erl')):
            shutil.copy2(erl, build_abs)
        for erl in glob.glob(os.path.join(self._abs(paths['prebuilt_dir']), '*.ERL')):
            dst = os.path.join(build_abs, os.path.basename(erl).lower())
            if not os.path.exists(dst):
                shutil.copy2(erl, dst)

        # STEP 3: Build-Tools (M80 Assembler, LINKMT Linker) nach build/ kopieren
        # cparun bleibt in tools/ und wird mit -dir auf build/ gelenkt
        if variant in self.RECHNER:
            self._schreibe_kennung(variant, build_abs)
        self.log("[STEP 3] Kopiere Build-Tools nach build/")
        for tool in ['m80.com', 'linkmt.com']:
            src = os.path.join(self._abs(paths['tools_dir']), tool)
            if os.path.isfile(src):
                shutil.copy2(src, build_abs)
        self._build_modules(paths['module_sources'], build_abs)

        # STEP 4: Assemblieren mit M80 - Listing erzeugen (für /p:-Wert-Extraktion)
        # Das Listing enthält den /p:-Wert, der für den Linker benötigt wird.
        # Ist die Listing-Option aktiv, wird das vollständige Listing zusätzlich in
        # die Datei bios.prn geschrieben (M80-Syntax: ,listing=quelle). Der /p:-Wert
        # wird unabhängig davon weiterhin über die Konsolenausgabe (.printx) ermittelt.
        cparun_abs = self._abs(self.cparun)
        if make_listing:
            self.log("[STEP 4] Assemblieren mit M80 (Listing -> bios.prn)")
            m80_arg = f',bios.prn={main_src}/L'
        else:
            self.log("[STEP 4] Assemblieren mit M80")
            m80_arg = f'={main_src}/L'
        for _ in range(4):
            result = self._run(
                [cparun_abs, 'm80', m80_arg],
                cwd=build_abs, check=False
            )
            self._pruefe_bios_meldungen(result.stdout or '')
            fehlt = self._bios_ueberlauf(result.stdout or '')
            if not fehlt:
                break
            self._biosln_vergroessern(os.path.join(build_abs, f'{main_src}.mac'), fehlt)
        else:
            raise RuntimeError("Das BIOS bleibt zu lang, seine Interruptvektoren würden überschrieben "
                               "(siehe Protokoll)")

        # STEP 5: M80 Assemblierung - ERL-Datei (relocatable Objektcode) erzeugen
        self.log(f"[STEP 5] Assembliere {main_src}.erl")
        assembliert = self._run(
            [cparun_abs, 'm80', f'{main_src}.erl={main_src}'],
            cwd=build_abs
        )
        self._pruefe_m80(assembliert, f'{main_src}.mac')

        # STEP 6: /p:-Wert (Load-Adresse) aus der M80-Ausgabe extrahieren
        # und alle Module mit LINKMT zu @OS.COM zusammenlinken
        asm_output = (result.stdout or '') + (result.stderr or '')
        p_value = self._extract_p_value(asm_output)
        if not p_value:
            raise RuntimeError("Kein /p:-Wert in der M80-Ausgabe gefunden!")
        self.log(f"[STEP 6] Linken mit /p:{p_value}")
        # Reihenfolge: cpabas (BIOS-Basis), ccp (Console Command Processor),
        # bdos (Basic Disk Operating System), bios/biop (BIOS der Variante)
        self._run(
            [cparun_abs, 'linkmt', f'@OS=cpabas,ccp,bdos,{main_src}/p:{p_value}'],
            cwd=build_abs
        )

        # STEP 7: Temporäre Dateien aufräumen (alles außer @os.com entfernen)
        # Das Listing bios.prn (*.prn) ist bewusst nicht in den Mustern enthalten
        # und bleibt daher erhalten.
        self.log("[STEP 7] Aufräumen temporärer Dateien")
        for pattern in ['*.syp', '*.rel', '*.mac', '*.MAC', '*.erl',
                        'm80.com', 'linkmt.com']:
            for f in glob.glob(os.path.join(build_abs, pattern)):
                basename = os.path.basename(f).lower()
                if basename != '@os.com':
                    os.remove(f)

        # Listing nachbearbeiten: Emulator schreibt den Namen evtl. groß (BIOS.PRN)
        if make_listing:
            prn_abs = self._abs(listing_rel)
            if not os.path.isfile(prn_abs):
                upper = os.path.join(build_abs, 'BIOS.PRN')
                if os.path.isfile(upper):
                    os.replace(upper, prn_abs)
            if os.path.isfile(prn_abs):
                size = os.path.getsize(prn_abs)
                self.log(f"[INFO] M80-Listing erzeugt: {listing_rel} ({size} Bytes)")
            else:
                self.log("[WARNUNG] M80-Listing bios.prn wurde nicht erzeugt!")

        self.log("[FERTIG] @OS.COM wurde erfolgreich erzeugt.")
        if variant in self.RECHNER:
            self.build_format(variant)
        if not variant.startswith(self.BASIS_VARIANTE):
            self.build_urlader(variant)
        elif self._mit_gide(config):
            self.build_urlader(self.ZUSATZ_VARIANTE)

    def _kopiere_basis(self, ordner, build_abs):
        """Gemeinsame Quellen flach nach build/ kopieren: M80 kennt keine Unterordner."""
        herkunft = {}
        for quelle in ordner:
            for mac in sorted(glob.glob(os.path.join(self._abs(quelle), '*.mac'))):
                name = os.path.basename(mac)
                if name in herkunft:
                    raise RuntimeError(f"{name} gibt es zweimal: in {herkunft[name]} und {quelle}")
                herkunft[name] = quelle
                shutil.copy2(mac, build_abs)

    def _schreibe_kennung(self, variant, build_abs):
        """build/bioskenn.mac: Rechner und Pruefsumme aller Quellen dieses Systems.

        Gleiche Quellen und Einstellungen ergeben dieselbe Kennung.  FORMAT.COM findet damit zu dem
        laufenden System die Datei, aus der es stammt.
        """
        summe = 0
        for pfad in sorted(glob.glob(os.path.join(build_abs, '*.mac'))):
            with open(pfad, 'rb') as f:
                summe = zlib.crc32(f.read(), summe)
        with open(os.path.join(build_abs, 'bioskenn.mac'), 'w', newline='\r\n') as f:
            f.write("; Kennung des Systems, vom Bau erzeugt (cpa_builder.py), fuer FORMAT.COM\n"
                    f"\tdb\t'ID',{self.RECHNER[variant]},1\n"
                    f"\tdw\t0{summe & 0xFFFF:04x}h,0{summe >> 16:04x}h\n")

    def _format_ist_aktuell(self, bootsektor):
        ziel = self._abs(os.path.join(self.FORMAT_BUILD, 'format.com'))
        return os.path.isfile(ziel) and all(
            os.path.getmtime(q) <= os.path.getmtime(ziel)
            for q in [*glob.glob(os.path.join(self._abs(self.FORMAT_DIR), '*.mac')), os.path.abspath(__file__),
                      self._abs(bootsektor)])

    def build_format(self, variant):
        """FORMAT.COM fuer den Rechner der Variante bauen: build/format/format.com."""
        ordner = self._abs(self.FORMAT_BUILD)
        shutil.rmtree(ordner, ignore_errors=True)
        os.makedirs(ordner)
        for mac in sorted(glob.glob(os.path.join(self._abs(self.FORMAT_DIR), '*.mac'))):
            shutil.copy2(mac, ordner)
        for tool in ('m80.com', 'linkmt.com'):
            shutil.copy2(self._abs(os.path.join(self.TOOLS_DIR, tool)), ordner)

        # Bootsektor: Vorlage ohne Laenge des Systems, bootln = Platz dafuer
        if variant in self.K8915_VARIANTEN:
            marke = b'\xfe\xca'
            boot = ((self.K8915_LADEADRESSE.to_bytes(2, 'little') * 2 + bytes(7) + b'\x05\x05\x05').ljust(16, b'\0')
                    + self._umlader_k8915(0xCAFE))
        elif variant in self.PRG710_VARIANTEN:
            marke = b'\xfe\xca'
            boot = self._lader_prg710(0xCAFE)
        else:
            marke = None
            with open(self._abs(self._paths(variant)['bootsector']), 'rb') as f:
                boot = f.read()
            if self.RECHNER[variant] == 1:
                # Nur Kopf 0 der ersten beiden Zylinder trägt etwas, dazwischen und dahinter liegt Füllbyte.
                spur = 26 * 128
                if set(boot[spur:2 * spur] + boot[3 * spur:]) - {boot[-1]}:
                    raise RuntimeError('Bootabbild des A5120: unerwarteter Inhalt auf Kopf 1')
                boot = boot[:spur] + boot[2 * spur:3 * spur]
        if marke:
            platz = boot.index(marke)
        else:
            platz = self.PC1715_LADEEINTRAG + 2 if variant in self.BOOTSEC_PER_VARIANT else 0
        zeilen = [f'boots:\t; {len(boot)} Byte, vom Bau erzeugt (cpa_builder.py)']
        zeilen += ['\tdb\t' + ','.join(f'0{b:02x}h' for b in boot[i:i + 16]) for i in range(0, len(boot), 16)]
        zeilen += [f'bootl\tequ\t{len(boot)}', f'bootln\tequ\t{platz}']
        for name, text in (('fmtboot.mac', '\n'.join(zeilen) + '\n'),
                           ('fmtrech.mac', f'rechner\tequ\t{self.RECHNER[variant]}\n')):
            with open(os.path.join(ordner, name), 'w', newline='\r\n') as f:
                f.write(text)

        cparun = self._abs(self.cparun)
        self.log("[FORMAT] Assembliere und linke format.com")
        self._pruefe_m80(self._run([cparun, 'm80', 'format.erl=format'], cwd=ordner), 'format.mac')
        self._run([cparun, 'linkmt', 'format=format/p:100'], cwd=ordner)
        for name in os.listdir(ordner):
            if name.lower() != 'format.com':
                os.remove(os.path.join(ordner, name))
            elif name != 'format.com':
                os.replace(os.path.join(ordner, name), os.path.join(ordner, 'format.com'))
        if not os.path.isfile(os.path.join(ordner, 'format.com')):
            raise RuntimeError("format.com wurde nicht erzeugt")

    def _build_modules(self, sources, build_abs):
        """CPABAS, CCP und BDOS aus den Quellen zu build/<modul>.erl assemblieren.

        M80 meldet Fehler nur im Text, nicht im Rueckgabewert.  Das Modul aus prebuilt/
        wird deshalb vorher entfernt, damit es nach einem Fehler nicht still gelinkt wird.
        """
        for modul, quelle in sources.items():
            self.log(f"[STEP 3] Assembliere {modul}.erl aus {quelle}")
            erl = os.path.join(build_abs, modul + '.erl')
            if os.path.isfile(erl):
                os.remove(erl)
            shutil.copy2(self._abs(quelle), os.path.join(build_abs, modul + '.mac'))
            result = self._run([self._abs(self.cparun), 'm80', f'{modul}.erl={modul}'], cwd=build_abs)
            self._pruefe_m80(result, quelle)
            if not os.path.isfile(erl):
                raise RuntimeError(f"M80 hat aus {quelle} kein {modul}.erl erzeugt")

    @staticmethod
    def _pruefe_m80(result, quelle):
        """Fehler ausloesen, wenn M80 welche meldet (sein Rueckgabewert sagt nichts aus)."""
        ausgabe = result.stdout or ''
        if 'No END statement' in ausgabe:
            # So sieht auch eine Quelle mit reinen LF-Zeilenenden aus: M80 ueberliest sie
            # und meldet trotzdem "No Fatal error"; gelinkt wuerde ein leeres Modul.
            raise RuntimeError(f"{quelle}: M80 findet kein END. Fehlt es nicht, hat die Datei "
                               "LF- statt CRLF-Zeilenenden.")
        if 'No Fatal error' not in ausgabe:
            raise RuntimeError(f"M80 meldet Fehler in {quelle} (siehe Protokoll)")

    @staticmethod
    def _ohne_steuerzeichen(ausgabe):
        """printh schreibt zwischen Text und Zahl ein Backspace."""
        return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', ausgabe)

    @classmethod
    def _bios_ueberlauf(cls, ausgabe):
        """Um wie viele Bytes biosln zu klein ist (0 = passt).

        Das BIOS schätzt seine Länge als Summe fester Zuschläge je Option und legt danach
        Ladeadresse und Interruptvektoren fest.  Reicht die Schätzung nicht, überschreibt der
        Code die Vektoren.  M80 gibt das nur als Text aus und meldet keinen Fehler.
        """
        m = re.search(r'vergroessern um\s+([0-9A-Fa-f]+)', cls._ohne_steuerzeichen(ausgabe))
        return int(m.group(1), 16) if m else 0

    @classmethod
    def _pruefe_bios_meldungen(cls, ausgabe):
        """Unzulässige Kombinationen, die das BIOS (bioschk.mac) selbst erkennt und nur ausgibt."""
        zeilen = [z.strip(' *\t\r') for z in cls._ohne_steuerzeichen(ausgabe).splitlines()]
        for i, z in enumerate(zeilen):
            if z.startswith('Neuuebersetzung notwendig'):
                raise RuntimeError(f"Das BIOS lehnt die Konfiguration ab: {zeilen[i - 1] if i else z}")

    def _biosln_vergroessern(self, quelle, bytes_):
        """Grundwert von biosln erhöhen, nur in der Kopie in build/."""
        with open(quelle, 'rb') as f:
            text = f.read()
        neu, anzahl = re.subn(rb'(?mi)^(biosln[ \t]+aset[^\n]*\n)',
                              rb'\g<1>biosln\taset\tbiosln+0%xh\r\n' % bytes_, text, count=1)
        if not anzahl:
            raise RuntimeError(f"BIOS um {bytes_} Bytes zu lang und kein biosln in {quelle}")
        with open(quelle, 'wb') as f:
            f.write(neu)
        self.log(f"[INFO] BIOS länger als geschätzt: biosln um {bytes_} Bytes vergrößert, neuer Durchlauf")

    def build_urlader(self, variant):
        """Lade-ROM (Urlader-EPROM) der Variante bauen, falls src/<variante>/urlader/*.mac existiert.

        Ergebnis: build/<name>.bin (z. B. k2526ul4.bin = Inhalt fuer einen 2708/2716).
        Ablauf wie das Original (make_URLADER_4.cmd): m80 -> m80 .erl -> linkmt -> .com = .bin.
        """
        paths = self._paths(variant)
        ul_dir = os.path.join(self._abs(paths['src_dir']), self.URLADER_SUBDIR)
        if not os.path.isdir(ul_dir):
            return
        build_abs = self._abs(paths['build_dir'])
        cparun_abs = self._abs(self.cparun)
        for mac in sorted(glob.glob(os.path.join(ul_dir, '*.mac'))):
            name = os.path.splitext(os.path.basename(mac))[0]
            self.log(f"[URLADER] {name}.bin bauen")
            for tool in ['m80.com', 'linkmt.com']:
                shutil.copy2(os.path.join(self._abs(paths['tools_dir']), tool), build_abs)
            shutil.copy2(mac, os.path.join(build_abs, name + '.mac'))
            self._run([cparun_abs, 'm80', f'={name}/L'], cwd=build_abs, check=False)
            self._run([cparun_abs, 'm80', f'{name}.erl={name}'], cwd=build_abs)
            self._run([cparun_abs, 'linkmt', f'{name}={name}'], cwd=build_abs)
            com = os.path.join(build_abs, name + '.com')
            if not os.path.isfile(com):
                raise RuntimeError(f"Urlader {name}: linkmt hat keine .com erzeugt")
            os.replace(com, os.path.join(build_abs, name + '.bin'))
            for pat in (name + '.mac', name + '.erl', name + '.rel', name + '.syp', name + '.prn',
                        'm80.com', 'linkmt.com'):
                f = os.path.join(build_abs, pat)
                if os.path.isfile(f):
                    os.remove(f)
            self.log(f"[URLADER] build/{name}.bin ({os.path.getsize(os.path.join(build_abs, name + '.bin'))} Bytes)"
                     " - auf einen EPROM brennen")

    @staticmethod
    def _extract_p_value(asm_output):
        """/p:-Linkwert (Load-Adresse) aus der M80-Assembler-Ausgabe extrahieren.

        Der M80-Assembler gibt am Ende der Assemblierung eine Zeile wie
        '/p:E800' aus. Steuerzeichen (z.B. Backspace \x08) zwischen /p: und
        dem Hex-Wert werden toleriert und vorher entfernt.

        Returns:
            str: Hex-Wert (z.B. 'E800') oder None wenn nicht gefunden
        """
        # Steuerzeichen (0x00-0x1F außer \n\r\t) entfernen
        cleaned = CPABuilder._ohne_steuerzeichen(asm_output)
        m = re.search(r'/p:\s*([0-9A-Fa-f]{4,})', cleaned)
        return m.group(1) if m else None

    # -----------------------------------------------------------------------
    # Diskettenimage - mit dem k1520DiskTool
    # -----------------------------------------------------------------------

    def _run_disktool(self, *args):
        """tools/k1520disktool aufrufen (Exit != 0 wird zum RuntimeError)."""
        # Der Formatkatalog liegt neben dem Programm, nicht in einer Installation.
        env = dict(os.environ, K1520_FORMATS=self._abs(os.path.join('tools', 'formats.yaml')))
        return self._run([self._abs(self.disktool), *args], env=env)

    @staticmethod
    def _mit_gide(config):
        return any(config.get(f'CONFIG_SYSTEM_ANZGIDE_{n}') == 'y' for n in range(1, 9))

    def _disk_files(self, variant, config):
        """Dateien der Systemdiskette in der Reihenfolge des Kopierens.

        @os.com steht vorn: der Bootkopf des PC 1715 setzt sie an den Anfang.  Dann folgen
        additions/<variante>/ und additions/.  Bei gleichem Namen gilt die Datei der Variante.
        """
        dateien = {'@OS.COM': os.path.join(self.BUILD_DIR, '@os.com')}
        if variant in self.RECHNER:
            dateien['FORMAT.COM'] = os.path.join(self.FORMAT_BUILD, 'format.com')
        varianten = [self.ADDITIONS_WIE.get(variant, variant)]
        if variant.startswith(self.BASIS_VARIANTE) and (
                self._mit_gide(config) or 'y' in (config.get('CONFIG_SYSTEM_RTCGUNX'),
                                                  config.get('CONFIG_SYSTEM_CRT_BWSHP'))):
            varianten.append(self.ZUSATZ_VARIANTE)
        for ordner in (*(os.path.join(self.ADDITIONS_DIR, v) for v in varianten), self.ADDITIONS_DIR):
            if not os.path.isdir(self._abs(ordner)):
                continue
            for fname in sorted(os.listdir(self._abs(ordner))):
                pfad = os.path.join(ordner, fname)
                if fname.startswith('.') or not os.path.isfile(self._abs(pfad)):
                    continue
                if fname.upper() in dateien:
                    self.log(f"  [INFO] {pfad} uebergangen, es gilt {dateien[fname.upper()]}")
                    continue
                dateien[fname.upper()] = pfad
        return list(dateien.values())

    def _bootkopf_mit_laenge(self, bootsector, os_datei):
        """Bootkopf des PC 1715 mit der Satzzahl von @os.com nach build/ schreiben.

        Der Urlader laedt genau so viele Saetze, wie im Bootkopf stehen; die Vorlage in
        prebuilt/ nennt 104 (13312 B).  Ein groesseres System wuerde abgeschnitten und
        bliebe beim Start mit leerem Bildschirm stehen.

        Returns:
            str: Pfad des angepassten Bootkopfs, relativ zum Projekt
        """
        with open(self._abs(bootsector), 'rb') as f:
            kopf = bytearray(f.read())
        p = self.PC1715_LADEEINTRAG
        if (len(kopf) != 128 or kopf[p:p + 2] != self.PC1715_LADEADRESSE.to_bytes(2, 'little')
                or kopf[p + 4] != 0xFF):
            raise RuntimeError(f"{bootsector}: kein Bootkopf des PC 1715")
        saetze = (os.path.getsize(self._abs(os_datei)) + 127) // 128
        kopf[p + 2:p + 4] = saetze.to_bytes(2, 'little')
        ziel = os.path.join(self.BUILD_DIR, 'bootsec.bin')
        with open(self._abs(ziel), 'wb') as f:
            f.write(kopf)
        self.log(f"[INFO] Bootkopf laedt {saetze} Saetze ({saetze * 128} Bytes) @os.com")
        return ziel

    def _umlader_k8915(self, laenge):
        """Maschinencode hinter dem Kopf der Systemspuren, siehe _bootabbild_k8915."""
        def wort(zahl):
            return zahl.to_bytes(2, 'little')
        return (b'\x3e\x8f\xd3\xa8'                                   # LD A,8FH; OUT (0A8H),A: ueberall RAM
                b'\xaf\x32\x04\x00'                                   # XOR A; LD (0004H),A: Laufwerk A
                b'\x21' + wort(self.K8915_LADEADRESSE + 26)           # LD HL,@os.com
                + b'\x11\x00\x01\x18\x02\x00\x00'                     # LD DE,0100H; JR $+4; 2 Byte frei
                + b'\x01' + wort(laenge)                              # LD BC,Laenge
                + b'\xed\xb0\xc3\x00\x01')                          # LDIR; JP 0100H

    def _bootabbild_k8915(self, os_datei):
        """Systemspuren des K8915 nach build/bootsec.bin schreiben: Kopf, Umlader, @os.com.

        Das Lade-ROM kann nur nach 4000H und hoeher laden (darunter liegen ROM und Bildschirm),
        @os.com laeuft aber ab 0100H.  Ein Umlader bringt es dorthin.  Er ueberspringt die
        Bytes 20H und 21H des Sektors: Sind beide 0, erkennt CP/A (biosdsk.mac), dass hier
        Systemspuren liegen und kein Verzeichnis.
        """
        with open(self._abs(os_datei), 'rb') as f:
            system = f.read()

        umlader = self._umlader_k8915(len(system))
        platz = self.K8915_SYSTEMSPUREN - 16 - len(umlader)
        if len(system) > platz:
            raise RuntimeError(f"@os.com ist mit {len(system)} Bytes zu gross fuer die Systemspuren des K8915 "
                               f"(hoechstens {platz}). Bitte Funktionen des Systems abwaehlen.")
        sektoren = -(-(16 + len(umlader) + len(system)) // 1024)
        # Ladeadresse, Einsprung, Sektoren in Zylinder 0 bis 2, frei, Sektoren je Spur, Pruefsumme
        kopf = (self.K8915_LADEADRESSE.to_bytes(2, 'little') * 2 + bytes((min(sektoren, 10), max(sektoren - 10, 0), 0))
                + bytes(4) + b'\x05\x05\x05')
        crc = 0xFFFF                                                   # CRC-CCITT, hoeherwertiges Byte zuerst
        for byte in kopf:
            crc ^= byte << 8
            for _ in range(8):
                crc = (crc << 1 ^ (0x1021 if crc & 0x8000 else 0)) & 0xFFFF
        abbild = kopf + crc.to_bytes(2, 'big') + umlader + system
        ziel = os.path.join(self.BUILD_DIR, 'bootsec.bin')
        with open(self._abs(ziel), 'wb') as f:
            f.write(abbild.ljust(self.K8915_SYSTEMSPUREN, b'\0'))
        self.log(f"[INFO] Systemspuren: {sektoren} von 20 Sektoren belegt")
        return ziel

    @staticmethod
    def _lader_prg710(laenge):
        """Bootsektor (128 Byte) vor @os.com, siehe _bootabbild_prg710."""
        lader = bytes.fromhex(
            '18 03 53 59 4c'           # 0400 JR 0405H; "SYL"
            'fd 21 70 04'              # 0405 LD IY,0470H        Auftrag fuer das ROM
            '3a fc 03 0f 0f 0f'        # 0409 LD A,(03FCH); RRCA x3   Startlaufwerk in Bit 5-6
            'fd 77 0b 06 04'           # 040F LD (IY+11),A; LD B,4
            'c5 cd fd 03 c1'           # 0414 PUSH BC; CALL 03FDH; POP BC   eine Seite lesen
            'fd 7e 0a fe 80'           # 0419 LD A,(IY+10); CP 80H    gelesen?
            '18 02 00 00'              # 041E JR 0422H; 2 Byte frei
            '28 05 cd f4 03 18 fe'     # 0422 JR Z,0429H; CALL 03F4H ("DISKERROR"); JR $
            'fd 7e 03 c6 14 fd 77 03'  # 0429 Ladeadresse + 1400H
            'fd 7e 0b ee 80 fd 77 0b'  # 0431 andere Seite
            'fa 3f 04 fd 34 0c'        # 0439 JP M,043FH; INC (IY+12)  nach Seite 1 naechste Spur
            '10 d3'                    # 043F DJNZ 0414H
            'f3 c3 45 60'              # 0441 DI; JP 6045H       weiter in der Kopie dieses Sektors
            '3a fc 03 32 04 00'        # 0445 LD A,(03FCH); LD (0004H),A   aktuelles Laufwerk
            '21 80 60 11 00 01 01'     # 044B LD HL,6080H; LD DE,0100H; LD BC,
        ) + laenge.to_bytes(2, 'little') + bytes.fromhex('ed b0 c3 00 01')   # LDIR; JP 0100H
        # +2 Ladeadresse, +4 Laenge, +10 Status, +11 Laufwerk/Seite/Sektor-1, +12 Spur
        auftrag = bytes.fromhex('00 00 00 60 00 14')
        return (lader.ljust(0x70, b'\0') + auftrag).ljust(0x80, b'\0')

    def _bootabbild_prg710(self, os_datei):
        """Systemspuren des PRG 710 und 710-1 nach build/bootsec.bin schreiben: Bootsektor, @os.com.

        Das Lade-ROM laedt 512 Byte nach 0400H, prueft "SY" ab 0402H und springt nach 0400H.  Danach
        liest der Bootsektor mit dem Unterprogramm 03FDH des ROMs beide Systemspuren nach 6000H und
        bringt @os.com nach 0100H.  Bytes 20H und 21H = 0: CP/A erkennt daran die Systemspuren.
        """
        with open(self._abs(os_datei), 'rb') as f:
            system = f.read()
        abbild = self._lader_prg710(len(system)) + system
        if len(abbild) > self.K8915_SYSTEMSPUREN:
            raise RuntimeError(f"@os.com ist mit {len(system)} Bytes zu gross fuer die Systemspuren des PRG 710 "
                               f"(hoechstens {self.K8915_SYSTEMSPUREN - 0x80}). Bitte Funktionen des Systems abwaehlen.")
        ziel = os.path.join(self.BUILD_DIR, 'bootsec.bin')
        with open(self._abs(ziel), 'wb') as f:
            f.write(abbild.ljust(self.K8915_SYSTEMSPUREN, b'\0'))
        self.log(f"[INFO] Systemspuren: {-(-len(abbild) // 1024)} von 20 Sektoren belegt")
        return ziel

    def build_diskimage(self, config):
        """Bootfaehiges Diskettenimage build/cpadisk.img erstellen.

        1. Leere Diskette mit Bootabbild anlegen
        2. @os.com und die Dateien aus additions/ kopieren
        3. Dateisystem pruefen und Inhalt anzeigen
        """
        variant = self.get_variant(config)
        if not variant:
            raise RuntimeError("Keine Systemvariante gewählt!")

        paths = self._paths(variant)
        _, fs, typ_text = self._get_disk_format(config)
        image = os.path.join(paths['build_dir'], 'cpadisk.img')
        bootsector = paths['bootsector']

        if not os.path.isfile(self._abs(paths['os_target'])):
            raise RuntimeError("@OS.COM nicht gefunden! Zuerst 'os' bauen.")
        if not os.path.isfile(self._abs(bootsector)):
            raise RuntimeError(f"Bootsektor nicht gefunden: {bootsector}")

        # Auch das alte HFE/SCP entfernen: sie gehoerten sonst zu einem frueheren Stand.
        for endung in ('img', 'hfe', 'scp'):
            alt = self._abs(os.path.join(paths['build_dir'], f'cpadisk.{endung}'))
            if os.path.isfile(alt):
                os.remove(alt)

        if variant in self.BOOTSEC_PER_VARIANT:
            bootsector = self._bootkopf_mit_laenge(bootsector, paths['os_target'])
        elif variant in self.K8915_VARIANTEN:
            bootsector = self._bootabbild_k8915(paths['os_target'])
        elif variant in self.PRG710_VARIANTEN:
            bootsector = self._bootabbild_prg710(paths['os_target'])

        self.log(f"[STEP 1] Lege Diskette an: {typ_text}, Bootsektor {bootsector}")
        if variant in self.PRG710_VARIANTEN:
            # Das k1520DiskTool nimmt fuer dieses Format nur Bootabbilder des K8915 an.  Im .img liegen die
            # Systemspuren unveraendert am Anfang.
            self._run_disktool('create', image, '--fs', fs)
            with open(self._abs(bootsector), 'rb') as quelle, open(self._abs(image), 'r+b') as ziel:
                ziel.write(quelle.read())
        else:
            self._run_disktool('create', image, '--fs', fs, '--boot', bootsector)

        self.log("[STEP 2] Kopiere @os.com und die Dateien aus additions/")
        self._run_disktool('put', image, *self._disk_files(variant, config), '--fs', fs, '--no-backup')

        self.log("[STEP 3] Pruefe die Diskette")
        self._run_disktool('check', image, '--fs', fs)
        self._run_disktool('ls', image, '-l', '--fs', fs)
        self.log(f"[DONE] Diskettenimage erstellt: {image}")

    # -----------------------------------------------------------------------
    # HFE/SCP-Konvertierung und Diskette schreiben
    # -----------------------------------------------------------------------

    def build_hfe_image(self, config):
        """Diskettenimage in HFE-Format konvertieren (für HxC Floppy-Emulator)."""
        image = os.path.join(self.BUILD_DIR, 'cpadisk.img')
        hfe_image = os.path.join(self.BUILD_DIR, 'cpadisk.hfe')
        _, fs, _ = self._get_disk_format(config)

        if not os.path.isfile(self._abs(image)):
            raise RuntimeError("cpadisk.img nicht gefunden! Zuerst Diskettenimage erstellen.")

        self.log("[STEP] Konvertiere nach HFE")
        self._run_disktool('save-as', image, hfe_image, '--fs', fs)
        self.log(f"[DONE] HFE-Image erstellt: {hfe_image}")

    def build_scp_image(self, config):
        """Diskettenimage in SCP-Format konvertieren (SuperCard Pro)."""
        self._ensure_gw()
        final_image = os.path.join(self.BUILD_DIR, 'cpadisk.img')
        scp_image = os.path.join(self.BUILD_DIR, 'cpadisk.scp')
        fmt, _, _ = self._get_disk_format(config)

        if not os.path.isfile(os.path.join(self.project_dir, final_image)):
            raise RuntimeError("cpadisk.img nicht gefunden! Zuerst Diskettenimage erstellen.")

        self.log(f"[STEP] Konvertiere nach SCP (Format: {fmt})")
        self._run([
            self.gw_cmd, 'convert',
            f'--diskdefs={self.CFG_FILE}', f'--format={fmt}',
            final_image, scp_image
        ])
        self.log(f"[DONE] SCP-Image erstellt: {scp_image}")

    def _k1520emu_gefunden(self):
        """Gefundene k1520emu (Installation oder Quellbaum) nacheinander liefern.

        Yields:
            tuple: (Ordner, Befehl), der Befehl startet die Python-Seite des DiskTools.
        """
        windows = platform.system() == 'Windows'
        eingestellt = os.environ.get(self.K1520_HOME_ENV)
        # Eine gesetzte Variable gilt allein: ein Tippfehler darin soll auffallen und
        # nicht still eine andere Installation benutzen.
        wurzeln = [eingestellt] if eingestellt else [
            os.path.join(os.path.dirname(self.project_dir), 'a5120emu'),
            os.path.join(os.path.expanduser('~'), 'K1520emu'),
        ]
        if windows and not eingestellt:
            # Vorgaben des Installers: "nur fuer mich" und "fuer alle".
            if os.environ.get('LOCALAPPDATA'):
                wurzeln.append(os.path.join(os.environ['LOCALAPPDATA'], 'Programs', 'K1520emu'))
            if os.environ.get('ProgramFiles'):
                wurzeln.append(os.path.join(os.environ['ProgramFiles'], 'K1520emu'))
        python = os.path.join('Scripts', 'python.exe') if windows else os.path.join('bin', 'python3')
        for wurzel in wurzeln:
            # Installation und Quellbaum sind gleich aufgebaut: venv/ und app/disktool/.
            interpreter = os.path.join(wurzel, 'venv', python)
            haupt = os.path.join(wurzel, 'app', 'disktool', 'main.py')
            if os.path.isfile(interpreter) and os.path.isfile(haupt):
                yield wurzel, [interpreter, haupt]

    def find_disktool_app(self):
        """Befehl, der die Oberflaeche des k1520DiskTool startet, oder None."""
        return next((befehl for _, befehl in self._k1520emu_gefunden()), None)

    def _find_physical_disktool(self):
        """Aufruf des DiskTools fuer echte Laufwerke suchen.

        Dieser Teil ist Python (Greaseweazle-Paket) und gehoert zu k1520emu;
        tools/k1520disktool kann nur Images.

        Returns:
            list: Befehl ohne Argumente (Interpreter, main.py) oder None, wenn es kein
            k1520emu gibt, das 'write-image' kennt.
        """
        eingestellt = os.environ.get(self.K1520_HOME_ENV)
        for wurzel, befehl in self._k1520emu_gefunden():
            # Aeltere Fassungen kennen den Befehl nicht.  Das steht im Programmtext und
            # laesst sich so entscheiden, bevor ein Laufwerk anlaeuft.
            try:
                with open(os.path.join(wurzel, 'app', 'disktool', 'physical_cli.py'),
                          encoding='utf-8') as f:
                    kennt_befehl = '"write-image"' in f.read()
            except OSError:
                kennt_befehl = False
            if kennt_befehl:
                return befehl
            self.log(f"[INFO] {wurzel} kennt 'write-image' noch nicht.")
        if eingestellt:
            raise RuntimeError(
                f"{self.K1520_HOME_ENV}={eingestellt}: dort liegt kein k1520emu, das Disketten "
                "schreiben kann. Variable berichtigen oder loeschen (dann schreibt gw).")
        return None

    def write_image(self, config):
        """Diskettenimage auf eine echte Diskette schreiben (ueber einen Greaseweazle).

        Der bisherige Inhalt der Diskette geht verloren.  Jede Spur wird zurueckgelesen.
        Geschrieben wird mit k1520emu, wenn eines da ist, sonst mit gw.  Entschieden wird
        VOR dem Schreiben: nach einem Fehler wird nicht der andere Weg versucht.
        """
        image = self._abs(os.path.join(self.BUILD_DIR, 'cpadisk.img'))
        fmt, fs, _ = self._get_disk_format(config)
        if not os.path.isfile(image):
            raise RuntimeError("cpadisk.img nicht gefunden! Zuerst Diskettenimage erstellen.")

        disktool = self._find_physical_disktool()
        if disktool:
            self.log("[STEP] Schreibe Diskettenimage auf Laufwerk (k1520emu)")
            self._write_with_disktool(disktool, fs, image)
        else:
            self._ensure_gw()
            self.log("[STEP] Schreibe Diskettenimage auf Laufwerk (gw)")
            self._write_with_gw(fmt, image)
        self.log("[DONE] Diskettenimage auf Laufwerk geschrieben und geprueft.")

    def _write_with_gw(self, fmt, image):
        """Image mit 'gw write' schreiben; die Ausgabe erscheint fortlaufend im Log."""
        cmd = [self.gw_cmd, 'write', f'--diskdefs={self.CFG_FILE}', f'--format={fmt}', image]
        self.log(f"  > {' '.join(cmd)}")
        # Ohne Zeitgrenze: eine Diskette dauert Minuten.  gw meldet auf stderr.
        with subprocess.Popen(cmd, cwd=self.project_dir, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors='replace',
                              bufsize=1) as proc:
            for zeile in proc.stdout:
                if zeile.strip():
                    self.log(f"    {zeile.rstrip()}")
            rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"Diskette nicht geschrieben: gw endete mit {rc}")

    def _write_with_disktool(self, disktool, fs, image):
        """Image mit dem k1520DiskTool schreiben (JSON-Zeilen, siehe --progress=json)."""
        cmd = disktool + ['--physical', '--write', '--progress=json', '--fs', fs,
                          'write-image', image]
        self.log(f"  > {' '.join(cmd)}")
        fehler, fertig, gemeldet = '', False, -10
        with subprocess.Popen(cmd, cwd=self.project_dir, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, encoding='utf-8',
                              errors='replace', bufsize=1) as proc:
            for zeile in proc.stdout:
                try:
                    satz = json.loads(zeile)
                    art = satz['art']
                except (ValueError, TypeError, KeyError):
                    # Kein Protokoll: Text von stderr (z. B. ein Python-Fehler) unveraendert zeigen.
                    if zeile.strip():
                        self.log(f"    {zeile.rstrip()}")
                    continue
                if art == 'fortschritt':
                    prozent = int(satz['anteil'] * 100)
                    if prozent >= gemeldet + 10:        # nicht jede der 160 Spuren melden
                        gemeldet = prozent
                        self.log(f"    {prozent} % - {satz['text']}")
                elif art == 'fehler':
                    fehler = satz['text']
                elif art == 'fertig':
                    fertig = True
            rc = proc.wait()
        if rc != 0 or not fertig:
            raise RuntimeError(f"Diskette nicht geschrieben: {fehler or f'DiskTool endete mit {rc}'}")

    # -----------------------------------------------------------------------
    # Gesamt-Build - Orchestriert alle Build-Schritte für ein Target
    # -----------------------------------------------------------------------

    def build(self, target, config):
        """Vollständigen Build für ein bestimmtes Target ausführen.

        Die Targets sind kaskadierend aufgebaut:
        - 'os': Nur @OS.COM assemblieren und linken
        - 'diskimage': OS + Diskettenimage (IMG)
        - 'diskimagehfe': OS + IMG + HFE
        - 'diskimagescp': OS + IMG + SCP-Konvertierung
        - 'writeimage': OS + IMG + auf Diskette schreiben

        Args:
            target: Build-Ziel (einer der oben genannten Strings)
            config: Config-Dict mit allen Konfigurationsoptionen
        """
        self.log(f"[START] Build-Target: {target}")
        maengel = self.pruefe_system(config)
        if maengel:
            raise RuntimeError('Diese Systemkonfiguration geht nicht: ' + '; '.join(maengel))
        if target != 'os':
            self._get_disk_format(config)       # unpassenden Diskettentyp vor dem Bau melden

        if target in ('os', 'diskimage', 'diskimagehfe', 'diskimagescp', 'writeimage'):
            self.build_os(config)

        if target in ('diskimage', 'diskimagehfe', 'diskimagescp', 'writeimage'):
            self.build_diskimage(config)

        if target == 'diskimagehfe':
            self.build_hfe_image(config)

        if target == 'diskimagescp':
            self.build_scp_image(config)

        if target == 'writeimage':
            self.write_image(config)

        self.log(f"[ENDE] Build-Target '{target}' abgeschlossen.")
