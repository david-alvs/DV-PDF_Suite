; Script oficial do instalador Windows (Inno Setup 6) — DV-PDF Suite
; Empacota o build rápido (onedir) com compressão LZMA2 ultra.

#define MyAppName "DV-PDF Suite"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "David Alves"
#define MyAppURL "https://github.com/david-alvs/DV-PDF_Suite"
#define MyAppExeName "DV-PDF_Suite.exe"
#define MyAppId "{{D4B5A7E9-2B4C-4F92-9A61-7C38F0A5D200}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
LicenseFile=..\LICENSE
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=DV-PDF_Suite_Setup_v{#MyAppVersion}
SetupIconFile=..\img\pdf.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
LZMAUseSeparateProcess=yes
WizardStyle=modern
WizardResizable=no
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
CloseApplications=yes
RestartApplications=no
VersionInfoVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
VersionInfoDescription=Instalador oficial do {#MyAppName} (100% Offline)

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "contextmenu"; Description: "Adicionar ""Abrir com DV-PDF Suite"" no menu de contexto de arquivos PDF e imagens"; GroupDescription: "Integração com o Windows:"

[Files]
Source: "..\dist\DV-PDF_Suite\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Comment: "Suíte desktop moderna, leve e 100% offline para PDFs"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; Comment: "Suíte desktop moderna, leve e 100% offline para PDFs"

[Registry]
; Remove entrada legada exclusiva de .pdf (v2.0.0) para evitar duplicidade no menu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.pdf\shell\DVPDFSuite"; Flags: deletekey dontcreatekey

; Submenu de contexto "Abrir com DV-PDF Suite" para PDFs e imagens (sem alterar o leitor padrão)
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Abrir com {#MyAppName}"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite"; ValueType: string; ValueName: "SubCommands"; ValueData: ""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite"; ValueType: string; ValueName: "AppliesTo"; ValueData: "System.FileExtension:="".pdf"" OR System.FileExtension:="".png"" OR System.FileExtension:="".jpg"" OR System.FileExtension:="".jpeg"" OR System.FileExtension:="".webp"" OR System.FileExtension:="".bmp"" OR System.FileExtension:="".tif"" OR System.FileExtension:="".tiff"""; Tasks: contextmenu

; Ação 1: Abrir todos os arquivos selecionados na mesma janela
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite\shell\01_same_instance"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Abrir juntos na mesma janela"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite\shell\01_same_instance"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite\shell\01_same_instance"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite\shell\01_same_instance\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" --same-instance ""%1"""; Tasks: contextmenu

; Ação 2: Abrir cada arquivo em uma janela separada
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite\shell\02_separate_instances"; ValueType: string; ValueName: "MUIVerb"; ValueData: "Abrir em janelas separadas"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite\shell\02_separate_instances"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite\shell\02_separate_instances"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\*\shell\DVPDFSuite\shell\02_separate_instances\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" --new-window ""%1"""; Tasks: contextmenu

; Registro de App Paths para facilitar execução via Windows Run / Explorer
Root: HKA; Subkey: "Software\Microsoft\Windows\CurrentVersion\App Paths\{#MyAppExeName}"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName}"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Microsoft\Windows\CurrentVersion\App Paths\{#MyAppExeName}"; ValueType: string; ValueName: "Path"; ValueData: "{app}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
