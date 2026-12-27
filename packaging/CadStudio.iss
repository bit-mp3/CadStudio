#ifndef Bundle
  #error Specify /DBundle=path to the staged CadStudio.bundle
#endif
#define Version "3.0.0"
#define Marker(str Path) Local[0] = FileOpen(Path), Local[1] = FileRead(Local[0]), FileClose(Local[0]), Local[1]
#define ModuleVersion(str Id) Marker(Bundle + "\Contents\modules\" + Id + ".version")
#if Marker(Bundle + "\CadStudio.version") != Version
  #error The staged core version does not match Setup
#endif
#if !FileExists(Bundle + "\Contents\tray\CadStudio.Tray.exe")
  #error Build the CadStudio update center before the full installer
#endif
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
VersionInfoDescription=CadStudio for AutoCAD and nanoCAD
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
ShowLanguageDialog=yes
Compression=lzma2/normal
SolidCompression=yes
CloseApplications=no
RestartApplications=no
SetupMutex=CadStudioSetup,Global\CadStudioSetup
ChangesEnvironment=no
AllowNoIcons=yes
SetupLogging=no
[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "ar"; MessagesFile: "compiler:Languages\Arabic.isl"
[Messages]
ru.ReadyLabel1=CadStudio {#Version} для AutoCAD + nanoCAD 25 под Windows x64
en.ReadyLabel1=CadStudio {#Version} for AutoCAD + nanoCAD 25 on Windows x64
de.ReadyLabel1=CadStudio {#Version} für AutoCAD + nanoCAD 25 unter Windows x64
es.ReadyLabel1=CadStudio {#Version} para AutoCAD + nanoCAD 25 en Windows x64
fr.ReadyLabel1=CadStudio {#Version} pour AutoCAD + nanoCAD 25 sous Windows x64
pt.ReadyLabel1=CadStudio {#Version} para AutoCAD + nanoCAD 25 no Windows x64
ar.ReadyLabel1=CadStudio {#Version} لبرنامج AutoCAD + nanoCAD 25 على Windows x64
ru.ReadyLabel2a=Закройте AutoCAD, nanoCAD и палитру. Установщик добавит файлы для AutoCAD 2007-2027 и отдельную палитру для nanoCAD 25. Для неё нужны .NET Framework 4.8 и WebView2.
en.ReadyLabel2a=Close AutoCAD, nanoCAD and the palette. Setup includes AutoCAD 2007-2027 tools and a separate palette for nanoCAD 25. The latter requires .NET Framework 4.8 and WebView2.
de.ReadyLabel2a=Schließen Sie AutoCAD, nanoCAD und die Palette. Die Installation enthält Werkzeuge für AutoCAD 2007-2027 und eine Palette für nanoCAD 25. Diese benötigt .NET Framework 4.8 und WebView2.
es.ReadyLabel2a=Cierre AutoCAD, nanoCAD y la paleta. Se incluyen herramientas para AutoCAD 2007-2027 y una paleta para nanoCAD 25. Esta requiere .NET Framework 4.8 y WebView2.
fr.ReadyLabel2a=Fermez AutoCAD, nanoCAD et la palette. Le programme installe les outils pour AutoCAD 2007-2027 et une palette pour nanoCAD 25. Celle-ci nécessite .NET Framework 4.8 et WebView2.
pt.ReadyLabel2a=Feche o AutoCAD, o nanoCAD e a paleta. A instalação inclui ferramentas para AutoCAD 2007-2027 e uma paleta para nanoCAD 25. Ela requer .NET Framework 4.8 e WebView2.
ar.ReadyLabel2a=أغلق AutoCAD وnanoCAD واللوحة. يتضمن التثبيت أدوات AutoCAD 2007-2027 ولوحة منفصلة لـ nanoCAD 25. تتطلب اللوحة .NET Framework 4.8 وWebView2.
ru.FinishedLabel=Откройте DWG. В nanoCAD 25 выберите в меню «Пуск» ярлык «CadStudio nanoCAD». В AutoCAD введите CADSTUDIOPALETTE. В версиях 2007-2011 сначала загрузите Start.lsp через APPLOAD.
en.FinishedLabel=Open a DWG. For nanoCAD 25, launch CadStudio nanoCAD from Start. For AutoCAD, enter CADSTUDIOPALETTE. In versions 2007-2011, first load Start.lsp with APPLOAD.
de.FinishedLabel=Öffnen Sie eine DWG. Starten Sie für nanoCAD 25 im Startmenü CadStudio nanoCAD. In AutoCAD geben Sie CADSTUDIOPALETTE ein. Vor 2012 laden Sie zuerst Start.lsp über APPLOAD.
es.FinishedLabel=Abra un DWG. Para nanoCAD 25, inicie CadStudio nanoCAD desde Inicio. En AutoCAD, ejecute CADSTUDIOPALETTE. En versiones anteriores a 2012, cargue primero Start.lsp con APPLOAD.
fr.FinishedLabel=Ouvrez un DWG. Pour nanoCAD 25, lancez CadStudio nanoCAD depuis le menu Démarrer. Dans AutoCAD, saisissez CADSTUDIOPALETTE. Avant 2012, chargez d’abord Start.lsp avec APPLOAD.
pt.FinishedLabel=Abra um DWG. Para o nanoCAD 25, abra CadStudio nanoCAD pelo menu Iniciar. No AutoCAD, digite CADSTUDIOPALETTE. Antes de 2012, carregue primeiro Start.lsp com APPLOAD.
ar.FinishedLabel=افتح ملف DWG. عند استخدام nanoCAD 25 شغّل CadStudio nanoCAD من قائمة ابدأ. في AutoCAD أدخل CADSTUDIOPALETTE. قبل إصدار 2012 حمّل Start.lsp أولاً باستخدام APPLOAD.
[CustomMessages]
ru.CenterTitle=Центр обновлений
en.CenterTitle=Update center
de.CenterTitle=Update-Center
es.CenterTitle=Centro de actualizaciones
fr.CenterTitle=Centre de mise à jour
pt.CenterTitle=Central de atualizações
ar.CenterTitle=مركز التحديثات
ru.CloseTray=Закройте центр обновлений CadStudio. Нажмите правой кнопкой на значок рядом с часами и выберите «Выйти из трея».
en.CloseTray=Close the CadStudio update center. Right-click its icon next to the clock and choose Exit tray app.
de.CloseTray=Schließen Sie das CadStudio Update-Center. Klicken Sie mit der rechten Maustaste auf das Symbol neben der Uhr und wählen Sie Tray-App beenden.
es.CloseTray=Cierre el centro de actualizaciones de CadStudio. Haga clic con el botón derecho en su icono junto al reloj y elija Salir de la bandeja.
fr.CloseTray=Fermez le centre de mise à jour de CadStudio. Faites un clic droit sur son icône près de l’horloge et sélectionnez Quitter l’application.
pt.CloseTray=Feche a central de atualizações do CadStudio. Clique com o botão direito no ícone ao lado do relógio e escolha Sair da bandeja.
ar.CloseTray=أغلق مركز تحديثات CadStudio. انقر بزر الفأرة الأيمن على الأيقونة بجوار الساعة واختر إنهاء تطبيق العلبة.
ru.VersionConflict=Уже установлена более новая версия CadStudio или не удалось проверить версию. Используйте последний полный установщик.
en.VersionConflict=A newer version of CadStudio is installed or the version could not be verified. Use the latest full installer.
de.VersionConflict=Eine neuere Version von CadStudio ist installiert oder die Version konnte nicht geprüft werden. Verwenden Sie das aktuelle vollständige Setup.
es.VersionConflict=Ya hay una versión más reciente de CadStudio o no se pudo comprobar la versión. Use el instalador completo más reciente.
fr.VersionConflict=Une version plus récente de CadStudio est installée ou la version est impossible à vérifier. Utilisez le dernier programme d’installation complet.
pt.VersionConflict=Uma versão mais recente do CadStudio está instalada ou não foi possível verificar a versão. Use o instalador completo mais recente.
ar.VersionConflict=تم تثبيت إصدار أحدث من CadStudio أو تعذر التحقق من الإصدار. استخدم أحدث برنامج تثبيت كامل.
ru.LegacyFolder=Файлы для старых версий AutoCAD
en.LegacyFolder=Files for older AutoCAD versions
de.LegacyFolder=Dateien für ältere AutoCAD-Versionen
es.LegacyFolder=Archivos para versiones anteriores de AutoCAD
fr.LegacyFolder=Fichiers des anciennes versions d’AutoCAD
pt.LegacyFolder=Arquivos para versões antigas do AutoCAD
ar.LegacyFolder=ملفات إصدارات AutoCAD السابقة
ru.AdminOnly=Для установки требуется обычный запуск EXE от имени администратора.
en.AdminOnly=Run the installer as an administrator.
de.AdminOnly=Starten Sie das Setup als Administrator.
es.AdminOnly=Ejecute el instalador como administrador.
fr.AdminOnly=Lancez le programme d’installation en tant qu’administrateur.
pt.AdminOnly=Execute o instalador como administrador.
ar.AdminOnly=شغّل برنامج التثبيت كمسؤول.
ru.AutodeskFolder=Для загрузки расширения необходим стандартный каталог Autodesk.
en.AutodeskFolder=The plug-in requires the default Autodesk folder.
de.AutodeskFolder=Die Erweiterung benötigt den Autodesk-Standardordner.
es.AutodeskFolder=La extensión requiere la carpeta predeterminada de Autodesk.
fr.AutodeskFolder=Le module nécessite le dossier Autodesk par défaut.
pt.AutodeskFolder=A extensão requer a pasta padrão da Autodesk.
ar.AutodeskFolder=تتطلب الإضافة مجلد Autodesk الافتراضي.
ru.CloseAutoCAD=Сохраните чертежи и закройте AutoCAD, nanoCAD и палитру CadStudio.
en.CloseAutoCAD=Save your drawings and close AutoCAD, nanoCAD and the CadStudio palette.
de.CloseAutoCAD=Speichern Sie die Zeichnungen und schließen Sie AutoCAD, nanoCAD und die CadStudio-Palette.
es.CloseAutoCAD=Guarde los dibujos y cierre AutoCAD, nanoCAD y la paleta de CadStudio.
fr.CloseAutoCAD=Enregistrez vos dessins et fermez AutoCAD, nanoCAD et la palette CadStudio.
pt.CloseAutoCAD=Salve os desenhos e feche o AutoCAD, o nanoCAD e a paleta do CadStudio.
ar.CloseAutoCAD=احفظ الرسومات وأغلق AutoCAD وnanoCAD ولوحة CadStudio.
ru.WebViewNeeded=Установите Microsoft Edge WebView2 Runtime с сайта Microsoft и повторите установку.
en.WebViewNeeded=Install Microsoft Edge WebView2 Runtime from Microsoft and try again.
de.WebViewNeeded=Installieren Sie die Microsoft Edge WebView2 Runtime von Microsoft und versuchen Sie es erneut.
es.WebViewNeeded=Instale Microsoft Edge WebView2 Runtime desde el sitio de Microsoft e inténtelo de nuevo.
fr.WebViewNeeded=Installez Microsoft Edge WebView2 Runtime depuis le site de Microsoft et réessayez.
pt.WebViewNeeded=Instale o Microsoft Edge WebView2 Runtime pelo site da Microsoft e tente novamente.
ar.WebViewNeeded=ثبّت Microsoft Edge WebView2 Runtime من موقع Microsoft وحاول مجددا.
ru.TwoCopies=Найдена вторая копия CadStudio в ProgramData или AppData. Сохраните её вне ApplicationPlugins и повторите установку.
en.TwoCopies=Another copy of CadStudio exists in ProgramData or AppData. Move it outside ApplicationPlugins and try again.
de.TwoCopies=Eine weitere Kopie von CadStudio liegt in ProgramData oder AppData. Verschieben Sie sie aus ApplicationPlugins und versuchen Sie es erneut.
es.TwoCopies=Se encontró otra copia de CadStudio en ProgramData o AppData. Muévala fuera de ApplicationPlugins e inténtelo de nuevo.
fr.TwoCopies=Une autre copie de CadStudio se trouve dans ProgramData ou AppData. Déplacez-la hors du dossier ApplicationPlugins et réessayez.
pt.TwoCopies=Há outra cópia do CadStudio em ProgramData ou AppData. Mova essa cópia para fora de ApplicationPlugins e tente novamente.
ar.TwoCopies=توجد نسخة أخرى من CadStudio في ProgramData أو AppData. انقلها خارج ApplicationPlugins وحاول مجددا.
ru.BackupFirst=Сохраните прежнюю папку CadStudio.bundle вне ApplicationPlugins и повторите установку.
en.BackupFirst=Move the old CadStudio.bundle folder outside ApplicationPlugins and try again.
de.BackupFirst=Verschieben Sie den alten Ordner CadStudio.bundle aus ApplicationPlugins und versuchen Sie es erneut.
es.BackupFirst=Mueva la carpeta CadStudio.bundle anterior fuera de ApplicationPlugins e inténtelo de nuevo.
fr.BackupFirst=Déplacez l’ancien dossier CadStudio.bundle hors du dossier ApplicationPlugins et réessayez.
pt.BackupFirst=Mova a pasta CadStudio.bundle antiga para fora de ApplicationPlugins e tente novamente.
ar.BackupFirst=انقل المجلد السابق CadStudio.bundle خارج ApplicationPlugins وحاول مجددا.
ru.BackupQuestion=Обнаружена версия 1.1.2. Переместить её в резервную папку и установить новую версию?
en.BackupQuestion=Version 1.1.2 was found. Move it to a backup folder and install the new version?
de.BackupQuestion=Version 1.1.2 gefunden. In einen Sicherungsordner verschieben und die neue Version installieren?
es.BackupQuestion=Se encontró la versión 1.1.2. ¿Moverla a una carpeta de respaldo e instalar la nueva versión?
fr.BackupQuestion=Version 1.1.2 détectée. La déplacer dans un dossier de sauvegarde et installer la nouvelle version ?
pt.BackupQuestion=Versão 1.1.2 encontrada. Mover para uma pasta de backup e instalar a nova versão?
ar.BackupQuestion=تم العثور على الإصدار 1.1.2. هل تريد نقله إلى مجلد احتياطي وتثبيت الإصدار الجديد؟
ru.KeepData=Чертежи и настройки останутся на месте.
en.KeepData=Your drawings and settings will stay in place.
de.KeepData=Ihre Zeichnungen und Einstellungen bleiben erhalten.
es.KeepData=Se conservarán los dibujos y la configuración.
fr.KeepData=Vos dessins et vos paramètres seront conservés.
pt.KeepData=Seus desenhos e configurações serão mantidos.
ar.KeepData=ستبقى الرسومات والإعدادات كما هي.
ru.BackupError=Не удалось сохранить прежнюю версию. Проверьте, закрыт ли AutoCAD.
en.BackupError=Could not back up the previous version. Make sure AutoCAD is closed.
de.BackupError=Die vorherige Version konnte nicht gesichert werden. Prüfen Sie, ob AutoCAD geschlossen ist.
es.BackupError=No se pudo guardar la versión anterior. Compruebe que AutoCAD esté cerrado.
fr.BackupError=Échec de la sauvegarde de la version précédente. Vérifiez qu’AutoCAD est fermé.
pt.BackupError=Falha ao salvar a versão anterior. Verifique se o AutoCAD está fechado.
ar.BackupError=تعذّر نسخ الإصدار السابق احتياطيا. تأكد من إغلاق AutoCAD.
[Files]
Source: "{#Bundle}\*"; DestDir: "{app}"; Excludes: "\CadStudio.version,\Contents\modules\*.version"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Bundle}\Contents\modules\*.version"; DestDir: "{app}\Contents\modules"; Flags: ignoreversion
Source: "{#Bundle}\CadStudio.version"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{commonprograms}\CadStudio\CadStudio nanoCAD"; Filename: "{app}\Contents\compat\CadStudio.Window.exe"; Parameters: "--nanocad"; Check: IsAdminInstallMode
Name: "{commonprograms}\CadStudio\CadStudio {cm:CenterTitle}"; Filename: "{app}\Contents\tray\CadStudio.Tray.exe"; Parameters: "--show"; Check: IsAdminInstallMode
Name: "{commonprograms}\CadStudio\{cm:LegacyFolder}"; Filename: "{app}\Contents\legacy"; Check: IsAdminInstallMode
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
  Result := True;
  try
    locator := CreateOleObject('WbemScripting.SWbemLocator');
    wmi := locator.ConnectServer('.', 'root\CIMV2');
    procs := wmi.ExecQuery('SELECT ProcessId FROM Win32_Process WHERE Name="acad.exe" OR Name="nCad.exe" OR Name="CadStudio.Window.exe"');
    Result := procs.Count > 0;
  except
    Log('Could not query active CAD applications. Operation blocked.');
  end;
end;

function ParseMarker(s: String; var a, b, c: Integer): Boolean;
var
  first, second: Integer;
begin
  Result := False;
  if (Length(s) < 5) or (Length(s) > 17) then exit;
  first := Pos('.', s);
  if first < 2 then exit;
  a := StrToIntDef(Copy(s, 1, first-1), -1);
  second := Pos('.', Copy(s, first+1, 17)) + first;
  if second <= first+1 then exit;
  b := StrToIntDef(Copy(s, first+1, second-first-1), -1);
  c := StrToIntDef(Copy(s, second+1, 17), -1);
  Result := (a >= 0) and (b >= 0) and (c >= 0) and
            (a <= 65535) and (b <= 65535) and (c <= 65535) and
            (s = IntToStr(a) + '.' + IntToStr(b) + '.' + IntToStr(c));
end;

function CanReplace(path, incoming: String): Boolean;
var
  old: AnsiString;
  a, b, c, x, y, z: Integer;
begin
  Result := False;
  if not ParseMarker(incoming, x, y, z) then exit;
  if FileExists(path) then begin
    if not LoadStringFromFile(path, old) then exit;
    if not ParseMarker(String(old), a, b, c) then exit;
    if (x < a) or ((x = a) and ((y < b) or ((y = b) and (z < c)))) then exit;
  end;
  { A fresh install or a pre-1.7 release has no module markers yet. }
  Result := True;
end;

function CompatibleVersions(target: String): Boolean;
var
  markers: String;
begin
  markers := target + '\Contents\modules\';
  Result := CanReplace(target + '\CadStudio.version', '{#Version}') and
            CanReplace(markers + 'sheets.version', '{#ModuleVersion("sheets")}') and
            CanReplace(markers + 'ventilation.version', '{#ModuleVersion("ventilation")}') and
            CanReplace(markers + 'areas.version', '{#ModuleVersion("areas")}') and
            CanReplace(markers + 'languages.version', '{#ModuleVersion("languages")}');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  target, legacy: String;
begin
  Result := '';
  target := ExpandConstant('{app}');
  if not IsAdminInstallMode then begin
    { Distribution smoke test. Never register or replace a plugin in this mode. }
    if IsAdmin or (ExpandConstant('{param:STAGE|0}') <> '1') or DirExists(target) or
       (Pos('\applicationplugins\', Lowercase(target) + '\') > 0) or
       (CompareText(ExtractFileName(target),'CadStudio.bundle') <> 0) then
      Result := CustomMessage('AdminOnly');
    exit;
  end;
  if (ExpandConstant('{param:STAGE|0}') <> '0') or
     (CompareText(target,InstallFolder('')) <> 0) then begin
    Result := CustomMessage('AutodeskFolder');
    exit;
  end;
  if CheckForMutexes('Local\CadStudio.Tray.1') then begin
    Result := CustomMessage('CloseTray');
    exit;
  end;
  if not CompatibleVersions(target) then begin
    Result := CustomMessage('VersionConflict');
    exit;
  end;
  if AcadRunning then begin
    Result := CustomMessage('CloseAutoCAD');
    exit;
  end;
  if not WebViewInstalled then begin
    Result := CustomMessage('WebViewNeeded') + ' https://developer.microsoft.com/microsoft-edge/webview2/';
    exit;
  end;
  legacy := ExpandConstant('{commonappdata}\Autodesk\ApplicationPlugins\CadStudio.bundle');
  if FileExists(legacy + '\PackageContents.xml') or
     FileExists(ExpandConstant('{userappdata}\Autodesk\ApplicationPlugins\CadStudio.bundle\PackageContents.xml')) then begin
    Result := CustomMessage('TwoCopies');
    exit;
  end;
  if DirExists(target) and not FileExists(target + '\CadStudio.version') then begin
    Result := CustomMessage('BackupFirst');
    if not FileExists(target + '\PackageContents.xml') or
       not FileExists(target + '\Contents\CadStudio.ServerPath.txt') then exit;
    if CompareText(GetSHA256OfFile(target + '\PackageContents.xml'),
        '3F3E72213F4DBCE731CB6099A49058D0ABA7714C17976419F399877B09627A12') <> 0 then exit;
    legacy := ExpandConstant('{commonpf64}\Autodesk\CadStudio-backup-1.1.2-') +
              GetDateTimeString('yyyymmdd-hhnnss', '-', '-');
    if WizardSilent or DirExists(legacy) then exit;
    if MsgBox(CustomMessage('BackupQuestion') + #13#10 +
        legacy + #13#10 + CustomMessage('KeepData'),
        mbConfirmation, MB_YESNO or MB_DEFBUTTON2) <> IDYES then exit;
    if RenameFile(target, legacy) then
      Result := ''
    else
      Result := CustomMessage('BackupError');
  end;
end;

function InitializeUninstall: Boolean;
begin
  Result := False;
  if CheckForMutexes('Local\CadStudio.Tray.1') then begin
    SuppressibleMsgBox(CustomMessage('CloseTray'), mbInformation, MB_OK, IDOK);
    exit;
  end;
  { Module patches are owned by this core and do not replace its uninstaller. }
  if not CanReplace(ExpandConstant('{app}\CadStudio.version'), '{#Version}') then begin
    SuppressibleMsgBox(CustomMessage('VersionConflict'), mbInformation, MB_OK, IDOK);
    exit;
  end;
  if AcadRunning then begin
    SuppressibleMsgBox(CustomMessage('CloseAutoCAD'), mbInformation, MB_OK, IDOK);
    exit;
  end;
  Result := True;
end;
