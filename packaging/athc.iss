; Inno Setup script for the athc installer.
;
; Compiled by packaging\release-build.ps1, which passes AppVersion, StagingDir,
; ConfigDir, DocsDir, LicenseFile, OutputDir and OutputBaseName with /D.
; Running ISCC on this file directly fails on the #error checks below.

#ifndef AppVersion
  #error AppVersion must be passed with /DAppVersion=...
#endif
#ifndef StagingDir
  #error StagingDir must be passed with /DStagingDir=...
#endif
#ifndef ConfigDir
  #error ConfigDir must be passed with /DConfigDir=...
#endif
#ifndef DocsDir
  #error DocsDir must be passed with /DDocsDir=...
#endif
#ifndef LicenseFile
  #error LicenseFile must be passed with /DLicenseFile=...
#endif
#ifndef OutputDir
  #error OutputDir must be passed with /DOutputDir=...
#endif
#ifndef OutputBaseName
  #error OutputBaseName must be passed with /DOutputBaseName=...
#endif

[Setup]
; One identity for every release, so a setup.exe installs over an older one in
; place (a newer one is refused, see [Code]).
AppId={{A60A37FC-32E8-41F5-BF9E-C78F8A2C53C2}
AppName=Assistant to the Head Coach
AppVersion={#AppVersion}
AppVerName=Assistant to the Head Coach {#AppVersion}
AppPublisher=Brian Jacobs
DefaultDirName={autopf}\Assistant to the Head Coach
DisableProgramGroupPage=yes
DisableDirPage=yes
; Per-user install: no admin rights needed.
PrivilegesRequired=lowest
; The bundled Python is 64-bit; refuse 32-bit Windows instead of installing an
; athc.exe that cannot start.
ArchitecturesAllowed=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename={#OutputBaseName}
Compression=lzma2
SolidCompression=yes
; The installer edits the user's PATH.
ChangesEnvironment=yes
WizardStyle=modern
UninstallDisplayName=Assistant to the Head Coach {#AppVersion}

[InstallDelete]
; Setup replaces files but never removes ones an older bundle had, and
; PyInstaller renames internals between builds - wipe the old bundle first.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
; The PyInstaller onedir bundle: athc.exe plus its interpreter and libraries.
Source: "{#StagingDir}\*"; DestDir: "{app}"; \
    Flags: recursesubdirs createallsubdirs ignoreversion
; Release docs are program files: refreshed on every install.
Source: "{#DocsDir}\*.txt"; DestDir: "{app}"; Flags: ignoreversion
; Renamed to .txt so double-clicking opens Notepad instead of prompting for an
; app.
Source: "{#LicenseFile}"; DestDir: "{app}"; DestName: "LICENSE.txt"; \
    Flags: ignoreversion
; User-owned config, in the folder athc reads it from: each file seeded only if
; it is missing, so edits survive an upgrade and a file new in a release is
; still added. Each file a release had to replace has its own entry below.
Source: "{#ConfigDir}\athc.toml"; DestDir: "{localappdata}\athc"; \
    Flags: onlyifdoesntexist
Source: "{#ConfigDir}\leagues\*"; DestDir: "{localappdata}\athc\leagues"; \
    Flags: recursesubdirs createallsubdirs onlyifdoesntexist
; The exceptions. 1.0.0 dropped a section from the game plan rules, and a
; 0.1.0 file stops every game plan check, so an install over a version before
; 1.0.0 replaces it.
Source: "{#ConfigDir}\leagues\PNFL\gameplan.toml"; \
    DestDir: "{localappdata}\athc\leagues\PNFL"; Flags: ignoreversion; \
    Check: InstalledBefore('1.0.0')
Source: "{#ConfigDir}\leagues\PCFL\gameplan.toml"; \
    DestDir: "{localappdata}\athc\leagues\PCFL"; Flags: ignoreversion; \
    Check: InstalledBefore('1.0.0')
; The release after 1.0.0 made the profile rules' allowed lists cover every
; category, the special ones included, and a 1.0.0 file names none of those: it
; would ban every punt and field goal, so an install over 1.0.0 or older
; replaces it.
Source: "{#ConfigDir}\leagues\PNFL\profile.toml"; \
    DestDir: "{localappdata}\athc\leagues\PNFL"; Flags: ignoreversion; \
    Check: InstalledBefore('1.0.1')
Source: "{#ConfigDir}\leagues\PCFL\profile.toml"; \
    DestDir: "{localappdata}\athc\leagues\PCFL"; Flags: ignoreversion; \
    Check: InstalledBefore('1.0.1')

[Icons]
; Every README in one Start menu folder: users who never open the install
; folder still find each command's file.
Name: "{autoprograms}\Assistant to the Head Coach\README"; \
    Filename: "{app}\README.txt"
Name: "{autoprograms}\Assistant to the Head Coach\autocontinue"; \
    Filename: "{app}\autocontinue.txt"
Name: "{autoprograms}\Assistant to the Head Coach\check-ppp"; \
    Filename: "{app}\check-ppp.txt"
Name: "{autoprograms}\Assistant to the Head Coach\config"; \
    Filename: "{app}\config.txt"
Name: "{autoprograms}\Assistant to the Head Coach\convert-pdb"; \
    Filename: "{app}\convert-pdb.txt"
Name: "{autoprograms}\Assistant to the Head Coach\fpi"; \
    Filename: "{app}\fpi.txt"
Name: "{autoprograms}\Assistant to the Head Coach\gameplan"; \
    Filename: "{app}\gameplan.txt"
Name: "{autoprograms}\Assistant to the Head Coach\generate-schedule"; \
    Filename: "{app}\generate-schedule.txt"
Name: "{autoprograms}\Assistant to the Head Coach\injuries"; \
    Filename: "{app}\injuries.txt"
Name: "{autoprograms}\Assistant to the Head Coach\playpool"; \
    Filename: "{app}\playpool.txt"
Name: "{autoprograms}\Assistant to the Head Coach\profile"; \
    Filename: "{app}\profile.txt"
Name: "{autoprograms}\Assistant to the Head Coach\scorebug"; \
    Filename: "{app}\scorebug.txt"
Name: "{autoprograms}\Assistant to the Head Coach\standings"; \
    Filename: "{app}\standings.txt"

[UninstallDelete]
; The whole config folder, user edits and added files included.
Type: filesandordirs; Name: "{localappdata}\athc"

[Registry]
; Put athc.exe on PATH for this user.
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; \
    ValueData: "{olddata};{app}"; Check: NeedsAddPath(ExpandConstant('{app}'))

[Run]
Filename: "{app}\README.txt"; Description: "Open the README"; \
    Flags: postinstall shellexec skipifsilent nowait

[Code]
var
  { The version installed when setup started, read then because setup writes
    its own version over it. HasInstalled is False with none installed, or one
    that does not parse. }
  HasInstalled: Boolean;
  InstalledVersion: Int64;

{ Stops when a newer version is installed; the same version or an older one is
  replaced in place. A version that does not parse never blocks. }
function InitializeSetup(): Boolean;
var
  Installed: string;
  ThisVersion: Int64;
begin
  Result := True;
  HasInstalled := RegQueryStringValue(HKA,
       'Software\Microsoft\Windows\CurrentVersion\Uninstall\' +
       ExpandConstant('{#SetupSetting("AppId")}') + '_is1',
       'DisplayVersion', Installed)
     and StrToVersion(Installed, InstalledVersion);
  if HasInstalled
     and StrToVersion('{#AppVersion}', ThisVersion)
     and (ComparePackedVersion(InstalledVersion, ThisVersion) > 0) then
  begin
    SuppressibleMsgBox('Assistant to the Head Coach ' + Installed +
      ' is installed, which is newer than this setup''s {#AppVersion}. ' +
      'Uninstall it first to install this version.',
      mbError, MB_OK, IDOK);
    Result := False;
  end;
end;

{ True when setup started over an installed version older than Version. }
function InstalledBefore(Version: string): Boolean;
var
  Limit: Int64;
begin
  Result := HasInstalled and StrToVersion(Version, Limit)
    and (ComparePackedVersion(InstalledVersion, Limit) < 0);
end;

{ True when Dir is not already one of the entries in the user's PATH. }
function NeedsAddPath(Dir: string): Boolean;
var
  Existing: string;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', Existing) then
  begin
    Result := True;
    exit;
  end;
  Result := Pos(';' + Uppercase(Dir) + ';', ';' + Uppercase(Existing) + ';') = 0;
end;

{ Drop the install dir from PATH on uninstall, leaving other entries intact. }
procedure RemoveFromPath(Dir: string);
var
  Existing: string;
  Cleaned: string;
  Part: string;
  P: Integer;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', Existing) then
    exit;
  Cleaned := '';
  Existing := Existing + ';';
  repeat
    P := Pos(';', Existing);
    Part := Trim(Copy(Existing, 1, P - 1));
    Existing := Copy(Existing, P + 1, Length(Existing));
    if (Part <> '') and (Uppercase(Part) <> Uppercase(Dir)) then
    begin
      if Cleaned <> '' then
        Cleaned := Cleaned + ';';
      Cleaned := Cleaned + Part;
    end;
  until Existing = '';
  RegWriteExpandStringValue(HKCU, 'Environment', 'Path', Cleaned);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    RemoveFromPath(ExpandConstant('{app}'));
end;
