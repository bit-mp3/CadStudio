#ifndef Bundle
  #error Specify /DBundle=path to the staged CadStudio.bundle
#endif
#define Version "1.3.0"
[Setup]
AppId={{FB9D9983-009F-44C7-B8FF-97A66BD6E6BE}
AppName=CadStudio
AppVersion={#Version}
AppPublisher=bit-mp3
AppPublisherURL=https://github.com/bit-mp3/CadStudio
AppSupportURL=https://github.com/bit-mp3/CadStudio/issues
AppUpdatesURL=https://github.com/bit-mp3/CadStudio/releases
DefaultDirName={code:InstallFolder}
OutputBaseFilename=CadStudio-Setup-x64
VersionInfoVersion={#Version}.0
VersionInfoProductName=CadStudio
VersionInfoDescription=CadStudio для AutoCAD
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=commandline
Uninstallable=IsAdminInstallMode
CreateUninstallRegKey=IsAdminInstallMode
UninstallFilesDir={app}\Uninstall
UsePreviousAppDir=no
UsePreviousPrivileges=no
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=no
DisableWelcomePage=yes
ShowLanguageDialog=no
Compression=lzma2/normal
SolidCompression=yes
CloseApplications=no
RestartApplications=no
ChangesEnvironment=no
AllowNoIcons=yes
SetupLogging=no
[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"
[Messages]
ReadyLabel1=CadStudio 1.3 для AutoCAD под Windows x64
ReadyLabel2a=Сохраните чертежи и закройте AutoCAD. Установщик скопирует файлы для версий с 2007 по 2027 год. До 2012 года нужна ручная загрузка через APPLOAD.
FinishedLabel=Откройте DWG в AutoCAD. Найдите вкладку «Чертежи» или введите CADSTUDIOPALETTE. В AutoCAD с 2007 по 2011 год сначала загрузите Start.lsp через APPLOAD. Папку с файлом можно открыть из меню «Пуск».
[Files]
Source: "{#Bundle}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{commonprograms}\CadStudio\Файлы для старых версий AutoCAD"; Filename: "{app}\Contents\legacy"; Check: IsAdminInstallMode
[Code]
function InstallFolder(Param: String): String;
begin
  if IsAdminInstallMode then
    Result := ExpandConstant('{commonpf64}\Autodesk\ApplicationPlugins\CadStudio.bundle')
  else
    Result := ExpandConstant('{localappdata}\CadStudio\Stage\CadStudio.bundle');
end;

function WebViewInstalled: Boolean;
var
  k, pv: String;
begin
  k := 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  Result := (RegQueryStringValue(HKLM32, k, 'pv', pv) or
             RegQueryStringValue(HKLM64, k, 'pv', pv) or
             RegQueryStringValue(HKCU, k, 'pv', pv)) and (pv <> '') and (pv <> '0.0.0.0');
end;

function AcadRunning: Boolean;
var
  locator, wmi, procs: Variant;
begin
  Result := False;
  try
    locator := CreateOleObject('WbemScripting.SWbemLocator');
    wmi := locator.ConnectServer('.', 'root\CIMV2');
    procs := wmi.ExecQuery('SELECT ProcessId FROM Win32_Process WHERE Name="acad.exe"');
    Result := procs.Count > 0;
  except
    Log('Could not query AutoCAD. File locks will be checked by Setup.');
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  target, legacy: String;
begin
  Result := '';
  target := ExpandConstant('{app}');
  if not IsAdminInstallMode then begin
    { Distribution smoke test. Never register or replace a plugin in this mode. }
    if (ExpandConstant('{param:STAGE|0}') <> '1') or DirExists(target) or
       (CompareText(ExtractFileName(target),'CadStudio.bundle') <> 0) then
      Result := 'Для установки требуется обычный запуск EXE от имени администратора.';
    exit;
  end;
  if CompareText(target,InstallFolder('')) <> 0 then begin
    Result := 'Для загрузки расширения необходим стандартный каталог Autodesk.';
    exit;
  end;
  if AcadRunning then begin
    Result := 'Закройте AutoCAD, сохранив чертежи, и повторите установку.';
    exit;
  end;
  if not WebViewInstalled then begin
    Result := 'Установите Microsoft Edge WebView2 Runtime с сайта Microsoft и повторите установку. https://developer.microsoft.com/microsoft-edge/webview2/';
    exit;
  end;
  legacy := ExpandConstant('{commonappdata}\Autodesk\ApplicationPlugins\CadStudio.bundle');
  if FileExists(legacy + '\PackageContents.xml') or
     FileExists(ExpandConstant('{userappdata}\Autodesk\ApplicationPlugins\CadStudio.bundle\PackageContents.xml')) then begin
    Result := 'Найдена вторая копия CadStudio в ProgramData или AppData. Сохраните её вне ApplicationPlugins и повторите установку.';
    exit;
  end;
  if DirExists(target) and not FileExists(target + '\CadStudio.version') then begin
    Result := 'Сохраните прежнюю папку CadStudio.bundle вне ApplicationPlugins и повторите установку.';
    if not FileExists(target + '\PackageContents.xml') or
       not FileExists(target + '\Contents\CadStudio.ServerPath.txt') then exit;
    if CompareText(GetSHA256OfFile(target + '\PackageContents.xml'),
        '3F3E72213F4DBCE731CB6099A49058D0ABA7714C17976419F399877B09627A12') <> 0 then exit;
    legacy := ExpandConstant('{commonpf64}\Autodesk\CadStudio-backup-1.1.2-') +
              GetDateTimeString('yyyymmdd-hhnnss', '-', '-');
    if WizardSilent or DirExists(legacy) then exit;
    if MsgBox('Обнаружена версия 1.1.2. Переместить её в резервную папку и установить новую версию?' + #13#10 +
        legacy + #13#10 + 'Чертежи и настройки останутся на месте.',
        mbConfirmation, MB_YESNO or MB_DEFBUTTON2) <> IDYES then exit;
    if RenameFile(target, legacy) then
      Result := ''
    else
      Result := 'Не удалось сохранить прежнюю версию. Проверьте, закрыт ли AutoCAD.';
  end;
end;

function InitializeUninstall: Boolean;
begin
  Result := not AcadRunning;
  if not Result then
    MsgBox('Закройте AutoCAD, предварительно сохранив чертежи.', mbInformation, MB_OK);
end;
