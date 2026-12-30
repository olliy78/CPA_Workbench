; CP/A Workbench - Windows-Installationsprogramm (Inno Setup ab 6.5)
;
; Gebaut wird es von paket_bauen.py, das die Angaben aus pins.json übergibt:
;   packaging\paket_bauen.py windows
;
; Ablauf: Python (mit Prüfsumme) und Qt werden VOR dem Kopieren geladen.  Fehlt das Netz,
; ist dann noch nichts verändert.  Der Anwender arbeitet in der Installation (die Workbench
; ändert src\); deshalb nur "für mich", nie unter C:\Programme, und deshalb führt
; bestand.py bei einem Update seine Änderungen in die neue Fassung über.
;
; Merke: Kommentare im Code-Abschnitt stehen in geschweiften Klammern und schachteln nicht,
; Konstanten wie "app" dort also ohne Klammern schreiben.

#ifndef Paket
  #error "Bitte ueber packaging/paket_bauen.py bauen"
#endif
#define PyUrl "https://github.com/astral-sh/python-build-standalone/releases/download/" \
  + Str(PyRelease) + "/cpython-" + PyVersion + "+" + Str(PyRelease) \
  + "-x86_64-pc-windows-msvc-install_only_stripped.tar.gz"

[Setup]
; Kennung der Anwendung, unverändert seit 0.3: daran erkennt ein Update den Vorgänger.
AppId={{A1C2332F-8688-4D5F-9E72-7461DD9937F4}
AppName=CPA Workbench
AppVersion={#Version}
AppPublisher=Olaf Krieger
AppPublisherURL=https://github.com/olliy78/CPA_Workbench
AppSupportURL=https://github.com/olliy78/CPA_Workbench/issues
DefaultDirName={localappdata}\Programs\CPA_Workbench
DefaultGroupName=CPA Workbench
DisableDirPage=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0.17763
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile={#Paket}\payload\LICENSE
SetupIconFile={#Paket}\payload\tools\cpa_workbench.ico
UninstallDisplayIcon={app}\tools\cpa_workbench.ico
OutputDir={#Ausgabe}
OutputBaseFilename=cpa-workbench-{#Version}-win-x64-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; .tar.gz kann nur die volle Auspackmethode
ArchiveExtraction=full
ExtraDiskSpaceRequired=420000000

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "{#Paket}\payload\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
; Schon vor dem Kopieren gebraucht, daher einzeln mit ExtractTemporaryFile geholt.
Source: "{#Paket}\payload\app\bestand.py"; Flags: dontcopy
Source: "{#Paket}\requirements.lock"; Flags: dontcopy
Source: "{#Paket}\wheels\*.whl"; Flags: dontcopy

[InstallDelete]
; Hinterlassenschaft der Versionen bis 0.3
Type: files; Name: "{app}\start_cpa_workbench.vbs"
Type: files; Name: "{app}\start_cpa_workbench.bat"
Type: files; Name: "{app}\cpa_workbench.ico"
Type: filesandordirs; Name: "{app}\.venv"

[Icons]
Name: "{group}\CPA Workbench"; Filename: "{app}\python\pythonw.exe"; Parameters: "-E -s ""{app}\cpa_workbench.py"""; WorkingDir: "{app}"; IconFilename: "{app}\tools\cpa_workbench.ico"
Name: "{group}\CP/A-Ordner"; Filename: "{app}"
Name: "{group}\{cm:UninstallProgram,CPA Workbench}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\CPA Workbench"; Filename: "{app}\python\pythonw.exe"; Parameters: "-E -s ""{app}\cpa_workbench.py"""; WorkingDir: "{app}"; IconFilename: "{app}\tools\cpa_workbench.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: "-E -s ""{app}\cpa_workbench.py"""; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,CPA Workbench}"; Flags: nowait postinstall skipifsilent; Check: Gelungen

[UninstallRun]
; Inno löscht alles, was es kopiert hat, auch geänderte Quellen.  Die kommen vorher beiseite.
Filename: "{app}\python\python.exe"; Parameters: "-B -E -s ""{app}\app\bestand.py"" retten ""{app}"""; Flags: runhidden waituntilterminated; RunOnceId: "Retten"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\build"
Type: filesandordirs; Name: "{app}\app\__pycache__"
Type: filesandordirs; Name: "{app}\app\ui\__pycache__"
Type: filesandordirs; Name: "{app}\tools\__pycache__"
Type: files; Name: "{app}\.config"
Type: files; Name: "{app}\installation.log"
Type: dirifempty; Name: "{app}\app\ui"
Type: dirifempty; Name: "{app}\app"
Type: dirifempty; Name: "{app}\tools"
Type: dirifempty; Name: "{app}"

[Code]
var
  Seite: TOutputProgressWizardPage;
  Umgebaut, Erfolg: Boolean;

procedure InitializeWizard;
begin
  Seite := CreateOutputProgressPage('Laufzeitumgebung einrichten',
    'Python, Qt und Greaseweazle werden geladen (rund 110 MB).');
end;

function Ziel(const Name: String): String;
begin
  Result := ExpandConstant('{app}\') + Name;
end;

procedure Notiere(const S: String);
begin
  Log(S);
  SaveStringsToUTF8FileWithoutBOM(Ziel('installation.log'), [S], True);
end;

procedure Zeile(const S: String; const Error, FirstLine: Boolean);
begin
  Notiere('    ' + S);
  Seite.SetText(Seite.Msg1Label.Caption, S);
end;

function Laufe(const Parameter: String): Boolean;
var
  Code: Integer;
begin
  Notiere('--- python ' + Parameter);
  Result := ExecAndLogOutput(Ziel('python\python.exe'), '-E -s -B ' + Parameter, ExpandConstant('{app}'),
    SW_HIDE, ewWaitUntilTerminated, Code, @Zeile) and (Code = 0);
end;

function Geladen(const Url, Datei: String; const Stand, Gesamt: Int64): Boolean;
begin
  if Gesamt > 0 then
    Seite.SetProgress(Integer(Stand * 30 div Gesamt), 100);
  Result := True;
end;

procedure AltesPythonZurueck;
begin
  if DirExists(Ziel('python.alt')) then begin
    DelTree(Ziel('python'), True, True, True);
    RenameFile(Ziel('python.alt'), Ziel('python'));
  end;
end;

function Einrichten: String;
var
  Archiv, Tmp: String;
begin
  Result := '';
  Tmp := ExpandConstant('{tmp}');
  Archiv := ExpandConstant('{param:PythonArchiv|}');   { schon geladen, auch fuer die Tests }
  Seite.SetText('Python {#PyVersion} laden', '');
  try
    if Archiv <> '' then begin
      if not FileCopy(Archiv, Tmp + '\python.tar.gz', False) or
         (CompareText(GetSHA256OfFile(Tmp + '\python.tar.gz'), '{#PySha256}') <> 0) then
        RaiseException('Python-Archiv unbrauchbar: ' + Archiv);
    end else
      DownloadTemporaryFile('{#PyUrl}', 'python.tar.gz', '{#PySha256}', @Geladen);
    Seite.SetText('Python auspacken', '');
    Seite.SetProgress(30, 100);
    { Erst die Kompression, dann das Archiv: 7-Zip sieht zwei Ebenen. }
    ExtractArchive(Tmp + '\python.tar.gz', Tmp, '', False, nil);
  except
    Result := 'Python ließ sich nicht laden: ' + GetExceptionMessage;
    Exit;
  end;

  { Ein python.alt stammt aus einem abgebrochenen Lauf und ist dann die gueltige Fassung. }
  if DirExists(Ziel('python.alt')) then
    DelTree(Ziel('python'), True, True, True)
  else if DirExists(Ziel('python')) and not RenameFile(Ziel('python'), Ziel('python.alt')) then begin
    Result := 'Die CP/A Workbench läuft noch. Bitte beenden und die Installation wiederholen.';
    Exit;
  end;
  Umgebaut := True;
  try
    ExtractArchive(Tmp + '\python.tar', ExpandConstant('{app}'), '', True, nil);
  except
    Result := 'Python ließ sich nicht auspacken: ' + GetExceptionMessage;
    Exit;
  end;

  Seite.SetText('Qt laden (rund 80 MB)', '');
  Seite.SetProgress(45, 100);
  ExtractTemporaryFile('requirements.lock');
  if not Laufe('-m pip install --disable-pip-version-check --no-input --no-color --no-warn-script-location --no-cache-dir'
               + ' --only-binary :all: --require-hashes -r "' + Tmp + '\requirements.lock"') then begin
    Result := 'Qt ließ sich nicht laden. Kein Netz, ein Proxy oder ein Virenscanner?';
    Exit;
  end;
  Seite.SetText('Greaseweazle einrichten', '');
  Seite.SetProgress(90, 100);
  ExtractTemporaryFiles('*.whl');
  { pip nimmt keine Muster an, aber einen Ordner mit fertigen Paketen. }
  if not Laufe('-m pip install --disable-pip-version-check --no-input --no-color --no-warn-script-location'
               + ' --no-deps --no-index --find-links "' + Tmp + '" crcmod greaseweazle') then begin
    Result := 'Greaseweazle ließ sich nicht einrichten.';
    Exit;
  end;
  ExtractTemporaryFile('bestand.py');
  if not Laufe('"' + Tmp + '\bestand.py" sichern "' + ExpandConstant('{app}') + '"') then
    Result := 'Der vorhandene Stand ließ sich nicht sichern.';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  ForceDirectories(ExpandConstant('{app}'));
  DeleteFile(Ziel('installation.log'));
  Notiere('CP/A Workbench {#Version}, ' + GetWindowsVersionString);
  Seite.Show;
  try
    Result := Einrichten;
  finally
    Seite.Hide;
  end;
  if Result <> '' then begin
    Notiere('FEHLER: ' + Result);
    Result := Result + #13#10#13#10 + 'Protokoll: ' + Ziel('installation.log');
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep <> ssPostInstall then
    Exit;
  Seite.SetText('Prüfen (Testbau und Fenster)', '');
  Seite.Show;
  try
    Erfolg := Laufe('"' + Ziel('app\rauchtest.py') + '"')
              and Laufe('"' + Ziel('app\bestand.py') + '" zusammenfuehren "' + ExpandConstant('{app}') + '"');
  finally
    Seite.Hide;
  end;
  if Erfolg then
    DelTree(Ziel('python.alt'), True, True, True)
  else begin
    Notiere('FEHLER: Rauchtest nicht bestanden');
    SuppressibleMsgBox('Die CP/A Workbench läuft hier nicht. Eine vorherige Fassung wird wiederhergestellt.'
      + #13#10 + 'Protokoll: ' + Ziel('installation.log'), mbCriticalError, MB_OK, IDOK);
  end;
end;

function Gelungen: Boolean;
begin
  Result := Erfolg;
end;

{ Stille Installationen (und die Tests) erkennen den Fehlschlag am Rueckgabewert. }
function GetCustomSetupExitCode: Integer;
begin
  if Erfolg then Result := 0 else Result := 20;
end;

procedure DeinitializeSetup;
begin
  { Laeuft am Ende jedes Laufs, auch nach einem Abbruch. }
  if not Umgebaut or Erfolg then
    Exit;
  if DirExists(Ziel('.update-alt')) then
    Laufe('"' + ExpandConstant('{tmp}\bestand.py') + '" zurueck "' + ExpandConstant('{app}') + '"');
  if DirExists(Ziel('python.alt')) then
    AltesPythonZurueck
  else if not FileExists(Ziel('BESTAND.json')) then
    DelTree(Ziel('python'), True, True, True);
end;
