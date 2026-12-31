#define MyAppName "ZervxAiEditor"
#ifndef AppVersion
  #define AppVersion "0.15.0"
#endif

[Setup]
AppId={{0e674f9b-2c32-446a-b8f5-712d0eabed35}
AppName={#MyAppName}
AppVersion={#AppVersion}
AppVerName={#MyAppName} {#AppVersion}
AppPublisher=ZervxStudio
DefaultDirName={localappdata}\Programs\ZervxAiEditor
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=ZervxAiEditor-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\ZervxAiEditor.exe
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked

[Files]
Source: "..\dist\ZervxAiEditor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\ZervxAiEditor"; Filename: "{app}\ZervxAiEditor.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\ZervxAiEditor"; Filename: "{app}\ZervxAiEditor.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\ZervxAiEditor.exe"; Description: "Launch ZervxAiEditor"; Flags: postinstall nowait skipifsilent
