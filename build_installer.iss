#define MyAppVersion "4.0"
[Setup]
; --- Базовая информация ---
AppId=TaskTimer
UsePreviousAppDir=yes
AppName=TaskTimer
AppVersion={#MyAppVersion}
AppPublisher=TOMNY LABS

; Оставляем пустым, чтобы не создавать папку в меню "Установка и удаление" с именем издателя
AppPublisherURL=
AppSupportURL=
AppUpdatesURL=

; --- Магия для установки без прав админа в AppData ---
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
; Match reference installer mode so its uninstall log is reused.
ArchitecturesInstallIn64BitMode=
DefaultDirName={userappdata}\TaskTimer
DefaultGroupName=TaskTimer

; --- Настройки выходного файла ---
OutputDir=dist\v4-installer
OutputBaseFilename=TaskTimer_{#MyAppVersion}_Setup

; Иконка для самого файла установщика
SetupIconFile=unified_v4\assets\TaskTimer4.ico
UninstallDisplayIcon={app}\TaskTimer.exe

; --- Настройки сжатия (ультра-сжатие для библиотек ИИ) ---
Compression=lzma2
SolidCompression=yes

; --- Автоматическое закрытие программы при обновлении ---
CloseApplications=yes
RestartApplications=no


[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительно:"


[InstallDelete]
; An old non-system ICU with the same DLL name can prevent Qt 6.12 startup.
; Remove this obsolete binary only; user DB/settings/models are outside _internal.
Type: files; Name: "{app}\_internal\icuuc.dll"

[Files]
Source: "dist\v4\TaskTimer\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\v4\TaskTimer\COPYRIGHT.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\v4\TaskTimer\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\v4\TaskTimer\SOURCE_CODE.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\v4\TaskTimer\licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "dist\v4\TaskTimer\TaskTimer.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\v4\TaskTimer\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userdesktop}\TaskTimer"; Filename: "{app}\TaskTimer.exe"; Tasks: desktopicon
Name: "{userprograms}\TaskTimer"; Filename: "{app}\TaskTimer.exe"
[Run]
Filename: "{app}\TaskTimer.exe"; Description: "Запустить TaskTimer"; Flags: nowait postinstall skipifsilent
; Same AppId and install directory as reference 3.1.1. No user-data deletion.
