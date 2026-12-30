@echo off
rem Windows-Installer bauen.  Braucht git, Python und Inno Setup ab 6.5:
rem   winget install JRSoftware.InnoSetup
python "%~dp0paket_bauen.py" windows %*
