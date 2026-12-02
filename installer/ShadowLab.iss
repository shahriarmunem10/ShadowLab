#define MyAppName "ShadowLab"
#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

[Setup]
AppId={{B7B2A0D1-5C1E-4E5B-9D0A-6A7A5F0C9E11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Shahriar Munem
AppPublisherURL=https://github.com/shahriarmunem10/shadowlab
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=ShadowLab-Setup-{#MyAppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\ShadowLab.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\dist\ShadowLab\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\ShadowLab.exe"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\ShadowLab.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ShadowLab.exe"; Description: "Start ShadowLab"; Flags: nowait postinstall skipifsilent
