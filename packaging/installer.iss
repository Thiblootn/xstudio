; Inno Setup script. Build with: iscc /DAppVersion=0.3.0 packaging\installer.iss
#ifndef AppVersion
  #error Pass the version with /DAppVersion=x.y.z
#endif

[Setup]
AppId={{6E0B4B0E-5C2F-4E0B-9B57-2A3C1D7F9A41}
AppName=XStudio
AppVersion={#AppVersion}
AppPublisher=XStudio contributors
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\XStudio
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
OutputDir=..\dist
OutputBaseFilename=XStudio-Setup
SetupIconFile=xstudio.ico
UninstallDisplayIcon={app}\XStudio.exe
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no

[Tasks]
Name: desktopicon; Description: "Put an icon on the desktop"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\XStudio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\XStudio"; Filename: "{app}\XStudio.exe"; AppUserModelID: "XStudio.App"
Name: "{autodesktop}\XStudio"; Filename: "{app}\XStudio.exe"; AppUserModelID: "XStudio.App"; Tasks: desktopicon

[Run]
Filename: "{app}\XStudio.exe"; Description: "Open XStudio"; Flags: nowait postinstall skipifsilent
Filename: "{app}\XStudio.exe"; Flags: nowait; Check: WizardSilent
