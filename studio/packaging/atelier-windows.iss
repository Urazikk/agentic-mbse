#if Ver < EncodeVer(7, 1, 1)
  #error Inno Setup 7.1.1 ou plus est requis : Inno 6 ne gère pas les chemins Capella de plus de 260 caractères.
#endif
#ifndef Payload
  #error La variable Payload doit désigner le dossier Windows prêt à distribuer.
#endif
#ifndef Output
  #define Output "..\..\build\installers"
#endif
#ifndef Bootstrapper
  #error La variable Bootstrapper doit désigner le programme Microsoft WebView2 vérifié.
#endif

[Setup]
AppId={{0EE566A7-662E-409C-B7F5-52F34CFDB3EB}
AppName=Atelier MBSE
AppVersion=2.1.0-preview
AppPublisher=Projet PFE MBSE
DefaultDirName={localappdata}\Programs\Atelier MBSE
DefaultGroupName=Atelier MBSE
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
DisableWelcomePage=yes
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=no
UninstallDisplayIcon={app}\Atelier MBSE.exe
OutputDir={#Output}
OutputBaseFilename=Atelier-MBSE-Windows-x64-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Files]
Source: "{#Payload}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Bootstrapper}"; DestName: "MicrosoftEdgeWebview2Setup.exe"; Flags: dontcopy

[Icons]
Name: "{userdesktop}\Atelier MBSE"; Filename: "{app}\Atelier MBSE.exe"
Name: "{userprograms}\Atelier MBSE"; Filename: "{app}\Atelier MBSE.exe"

[Run]
Filename: "{app}\Atelier MBSE.exe"; Description: "Ouvrir Atelier MBSE"; Flags: nowait postinstall skipifsilent

[Code]
function WebViewPresent: Boolean;
var
  Version: String;
  Key: String;
begin
  Key := 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  Result := (RegQueryStringValue(HKCU, Key, 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0'));
  if not Result then
    Result := (RegQueryStringValue(HKLM32, Key, 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0'));
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ExitCode: Integer;
begin
  Result := '';
  if WebViewPresent then exit;
  WizardForm.StatusLabel.Caption := 'Installation du composant Microsoft WebView2…';
  ExtractTemporaryFile('MicrosoftEdgeWebview2Setup.exe');
  if not Exec(ExpandConstant('{tmp}\MicrosoftEdgeWebview2Setup.exe'), '/silent /install', '',
              SW_HIDE, ewWaitUntilTerminated, ExitCode) then
    Result := 'Le composant Microsoft WebView2 n’a pas pu démarrer. Vérifiez la connexion Internet puis réessayez.'
  else if not WebViewPresent then
    Result := 'Microsoft WebView2 n’a pas pu être installé. Vérifiez la connexion Internet puis réessayez.';
end;
