#ifndef Bundle
  #error Specify /DBundle=path to the staged CadStudio.bundle
#endif
#define Version "1.8.0"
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
VersionInfoDescription=CadStudio for AutoCAD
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
ru.ReadyLabel1=CadStudio {#Version} для AutoCAD под Windows x64
en.ReadyLabel1=CadStudio {#Version} for AutoCAD on Windows x64
de.ReadyLabel1=CadStudio {#Version} für AutoCAD unter Windows x64
es.ReadyLabel1=CadStudio {#Version} para AutoCAD en Windows x64
fr.ReadyLabel1=CadStudio {#Version} pour AutoCAD sous Windows x64
pt.ReadyLabel1=CadStudio {#Version} para AutoCAD no Windows x64
ar.ReadyLabel1=CadStudio {#Version} لبرنامج AutoCAD على Windows x64
ru.ReadyLabel2a=Сохраните чертежи и закройте AutoCAD. Установщик скопирует файлы для версий с 2007 по 2027 год. До 2012 года нужна ручная загрузка через APPLOAD.
en.ReadyLabel2a=Save your drawings and close AutoCAD. Setup will copy the files for AutoCAD 2007 to 2027. Versions before 2012 require manual loading with APPLOAD.
de.ReadyLabel2a=Speichern Sie die Zeichnungen und schließen Sie AutoCAD. Das Setup kopiert die Dateien für AutoCAD 2007 bis 2027. In Versionen vor 2012 laden Sie das Modul manuell über APPLOAD.
es.ReadyLabel2a=Guarde los dibujos y cierre AutoCAD. Se copiarán los archivos de AutoCAD 2007 a 2027. Las versiones anteriores a 2012 requieren la carga manual con APPLOAD.
fr.ReadyLabel2a=Enregistrez vos dessins et fermez AutoCAD. Les fichiers pour AutoCAD de 2007 à 2027 seront copiés. Avant 2012, utilisez APPLOAD pour le chargement manuel.
pt.ReadyLabel2a=Salve os desenhos e feche o AutoCAD. O instalador copiará os arquivos para o AutoCAD de 2007 a 2027. Antes da versão 2012, use APPLOAD para o carregamento manual.
ar.ReadyLabel2a=احفظ الرسومات وأغلق AutoCAD. سينسخ برنامج التثبيت ملفات الإصدارات من 2007 إلى 2027. للإصدارات السابقة لعام 2012 حمّل الإضافة يدويا باستخدام APPLOAD.
ru.FinishedLabel=Откройте DWG в AutoCAD. Найдите вкладку «Чертежи» или введите CADSTUDIOPALETTE. В AutoCAD с 2007 по 2011 год сначала загрузите Start.lsp через APPLOAD. Папку с файлом можно открыть из меню «Пуск».
en.FinishedLabel=Open a DWG in AutoCAD and run CADSTUDIOPALETTE. In versions 2007 to 2011, first load Start.lsp with APPLOAD. Open the file location from the Start menu.
de.FinishedLabel=Öffnen Sie eine DWG in AutoCAD und geben Sie CADSTUDIOPALETTE ein. Laden Sie in den Versionen 2007 bis 2011 zuerst Start.lsp über APPLOAD. Den Ordner finden Sie im Startmenü.
es.FinishedLabel=Abra un DWG en AutoCAD y ejecute CADSTUDIOPALETTE. De 2007 a 2011, cargue primero Start.lsp con APPLOAD. Abra la carpeta desde el menú Inicio.
fr.FinishedLabel=Ouvrez un fichier DWG dans AutoCAD et lancez CADSTUDIOPALETTE. Pour les versions 2007 à 2011, chargez d’abord Start.lsp avec APPLOAD. Le dossier est accessible depuis le menu Démarrer.
pt.FinishedLabel=Abra um DWG no AutoCAD e digite CADSTUDIOPALETTE. De 2007 a 2011, carregue primeiro Start.lsp com APPLOAD. Abra a pasta pelo menu Iniciar.
ar.FinishedLabel=افتح ملف DWG في AutoCAD ثم نفّذ CADSTUDIOPALETTE. في الإصدارات من 2007 إلى 2011 حمّل Start.lsp أولا باستخدام APPLOAD. يمكنك فتح المجلد من قائمة ابدأ.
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
ru.CloseAutoCAD=Сохраните чертежи и закройте AutoCAD.
en.CloseAutoCAD=Save your drawings and close AutoCAD.
de.CloseAutoCAD=Speichern Sie die Zeichnungen und schließen Sie AutoCAD.
es.CloseAutoCAD=Guarde los dibujos y cierre AutoCAD.
fr.CloseAutoCAD=Enregistrez vos dessins et fermez AutoCAD.
pt.CloseAutoCAD=Salve os desenhos e feche o AutoCAD.
ar.CloseAutoCAD=احفظ الرسومات وأغلق AutoCAD.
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
    procs := wmi.ExecQuery('SELECT ProcessId FROM Win32_Process WHERE Name="acad.exe"');
    Result := procs.Count > 0;
  except
    Log('Could not query AutoCAD. Operation blocked.');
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
