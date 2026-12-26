; Inno Setup script for Neko Tick
; After running build_exe.bat, open this file in Inno Setup Compiler (https://jrsoftware.org/isinfo.php)
; and click Compile to generate dist_setup\NekoTick_Setup.exe

#define MyAppName "Neko Tick"
#define MyAppVersion "1.0.0"
#define MyAppExeName "NekoTick.exe"
#define MyAppPublisher "HG Vibecode Finalboss"

[Setup]
AppId={{8F6E3D2A-7B1C-4E9A-9D5B-2C4A8F1E6B90}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoCompany={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
OutputDir=dist_setup
OutputBaseFilename=NekoTick_Setup
SetupIconFile=liquid_ui\neko-tick.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "samplemusic"; Description: "Cài sẵn nhạc mẫu vào thư mục Music"; Flags: checkedonce
Name: "desktopicon"; Description: "Create a &Desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: checkedonce

[Files]
; Bỏ nhạc vào thư mục "nhac" nằm cạnh file .iss này trước khi Compile
Source: "nhac\*"; DestDir: "{%USERPROFILE}\Music\Neko Tick"; Tasks: samplemusic; Flags: recursesubdirs createallsubdirs onlyifdoesntexist uninsneveruninstall skipifsourcedoesntexist
Source: "dist\NekoTick\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\_internal\liquid_ui\neko-tick.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\_internal\liquid_ui\neko-tick.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent
