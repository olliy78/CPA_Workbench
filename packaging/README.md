# Installer

```sh
packaging/paket_bauen.py linux       # dist/cpa-workbench-<version>-linux-x86_64.tar.gz
packaging/paket_bauen.py windows     # dist/cpa-workbench-<version>-win-x64-setup.exe
```

Für Windows wird [Inno Setup](https://jrsoftware.org/isinfo.php) ab 6.5 gebraucht. Das geht auch unter Linux mit wine; `ISCC` zeigt dann auf die `ISCC.exe`. Die Versionsnummer steht in `VERSION`.

| Datei | Aufgabe |
|-------|---------|
| `paket_bauen.py` | Dateiliste (eine für beide Systeme), Wheels für Greaseweazle und crcmod |
| `install.sh`, `uninstall.sh` | Linux |
| `cpa_workbench.iss` | Windows |
| `bestand.py` | Update und Deinstallation, ohne eigene Änderungen zu verlieren (beide Systeme) |
| `pins.json`, `requirements.lock` | Was geladen wird, mit Prüfsummen |

## Ablauf

1. Python laden ([python-build-standalone](https://github.com/astral-sh/python-build-standalone)) und die Prüfsumme vergleichen.
2. Qt und die Abhängigkeiten mit `pip --require-hashes`, Greaseweazle aus dem Paket.
3. Alten Stand sichern, Dateien kopieren.
4. Rauchtest (`app/rauchtest.py`): Diskettenimage bauen, Fenster öffnen.
5. Eigene Änderungen übernehmen. Schlägt vorher etwas fehl, kommt der alte Stand zurück.

## Auffrischen

- **Python:** `version`, `release` und beide `sha256` in `pins.json`; die Summen stehen in `SHA256SUMS` am Release. Bei einer neuen Nebenversion auch `requirements.lock` neu erzeugen.
- **Qt und Abhängigkeiten:** Der Befehl steht in `requirements.in`.
- **Greaseweazle:** `version`, `url`, `sha256` in `pins.json`, dazu `requirements-gw.txt`.

Danach `./run_tests.sh installer`.

## Testen unter wine

Qt braucht `icuuc.dll`, die zu Windows 10 gehört, in wine 10 aber fehlt. Ohne Ersatz scheitert dort der Rauchtest. Ein bereits geladenes Python-Archiv nimmt das Setup mit `/PythonArchiv=…`, `install.sh` mit `CPA_PYTHON_ARCHIV=…`.
