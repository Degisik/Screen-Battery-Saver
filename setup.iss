[Setup]
AppName=Screen Battery Saver
AppVersion=2.2
DefaultDirName={autopf}\Screen Battery Saver
DefaultGroupName=Screen Battery Saver
OutputBaseFilename=ScreenBatterySaverSeconds_Setup
Compression=lzma
SolidCompression=yes
UninstallDisplayIcon={app}\Screen Battery Saver.exe
PrivilegesRequired=lowest

[Files]
Source: "dist\Screen Battery Saver.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userstartup}\Screen Battery Saver"; Filename: "{app}\Screen Battery Saver.exe"; Parameters: "--startup"
Name: "{group}\Screen Battery Saver"; Filename: "{app}\Screen Battery Saver.exe"
Name: "{group}\Uninstall Screen Battery Saver"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\Screen Battery Saver.exe"; Description: "Launch application"; Flags: nowait postinstall skipifsilent
