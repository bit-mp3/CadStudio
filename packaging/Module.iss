; Compiled by modules.py. Only existing files listed by MODULES can be replaced.
[Setup]
AppId=CadStudio.Update.@@MODULE@@
AppName=CadStudio · {cm:@@MODULE@@}
AppVersion=@@VERSION@@
AppPublisher=bit-mp3
AppPublisherURL=https://github.com/bit-mp3/CadStudio
DefaultDirName={code:InstallFolder}
OutputBaseFilename=CadStudio-Update-@@MODULE@@-x64
VersionInfoVersion=@@VERSION@@.0
VersionInfoProductName=CadStudio
VersionInfoDescription=CadStudio module update (@@MODULE@@)
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=commandline
Uninstallable=no
CreateUninstallRegKey=no
UsePreviousAppDir=no
UsePreviousPrivileges=no
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableWelcomePage=yes
DisableReadyPage=no
ShowLanguageDialog=yes
Compression=lzma2/normal
SolidCompression=yes
CloseApplications=no
RestartApplications=no
SetupMutex=CadStudioSetup,Global\CadStudioSetup
ChangesEnvironment=no
AllowNoIcons=yes

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "ar"; MessagesFile: "compiler:Languages\Arabic.isl"

[Messages]
ru.ReadyLabel1=Обновление модуля CadStudio до версии @@VERSION@@
en.ReadyLabel1=Update CadStudio module to @@VERSION@@
de.ReadyLabel1=CadStudio-Modul auf @@VERSION@@ aktualisieren
es.ReadyLabel1=Actualizar el módulo de CadStudio a @@VERSION@@
fr.ReadyLabel1=Mise à jour du module CadStudio vers la version @@VERSION@@
pt.ReadyLabel1=Atualizar o módulo do CadStudio para @@VERSION@@
ar.ReadyLabel1=تحديث وحدة CadStudio إلى الإصدار @@VERSION@@
ru.ReadyLabel2a=Сохраните чертежи и закройте AutoCAD. Остальные модули, чертежи и настройки останутся без изменений.
en.ReadyLabel2a=Save your work and close AutoCAD. Other modules, drawings and settings will stay unchanged.
de.ReadyLabel2a=Speichern Sie die Zeichnungen und schließen Sie AutoCAD. Andere Module, Zeichnungen und Einstellungen bleiben unverändert.
es.ReadyLabel2a=Guarde los dibujos y cierre AutoCAD. No cambiarán los demás módulos, dibujos ni ajustes.
fr.ReadyLabel2a=Enregistrez les dessins et fermez AutoCAD. Les autres modules, les dessins et les paramètres ne changeront pas.
pt.ReadyLabel2a=Salve os desenhos e feche o AutoCAD. Os outros módulos, desenhos e configurações não serão alterados.
ar.ReadyLabel2a=احفظ الرسومات وأغلق AutoCAD. ستبقى الوحدات الأخرى والرسومات والإعدادات كما هي.

[CustomMessages]
ru.sheets=Листы и штампы
en.sheets=Sheets and title blocks
de.sheets=Blätter und Schriftfelder
es.sheets=Planos y cajetines
fr.sheets=Feuilles et cartouches
pt.sheets=Folhas e carimbos
ar.sheets=اللوحات وخانات العنوان
ru.ventilation=Вентиляция
en.ventilation=Ventilation
de.ventilation=Lüftung
es.ventilation=Ventilación
fr.ventilation=Ventilation
pt.ventilation=Ventilação
ar.ventilation=التهوية
ru.areas=Площади
en.areas=Room areas
de.areas=Raumflächen
es.areas=Áreas de habitaciones
fr.areas=Surfaces des pièces
pt.areas=Áreas dos ambientes
ar.areas=مساحات الغرف
ru.languages=Языки
en.languages=Languages
de.languages=Sprachen
es.languages=Idiomas
fr.languages=Langues
pt.languages=Idiomas
ar.languages=اللغات
ru.Incompatible=Нужна полная установка CadStudio с ядром @@CORE@@ в стандартной папке. Проверьте версию и файлы программы.
en.Incompatible=This update requires a complete CadStudio @@CORE@@ core installation in the default folder. Check the version and program files.
de.Incompatible=Erforderlich ist die vollständige Installation von CadStudio mit Kernversion @@CORE@@ im Standardordner. Prüfen Sie Version und Programmdateien.
es.Incompatible=Se requiere la instalación completa de CadStudio con núcleo @@CORE@@ en la carpeta predeterminada. Compruebe la versión y los archivos.
fr.Incompatible=Installez la version complète de CadStudio avec le noyau @@CORE@@ dans le dossier par défaut. Vérifiez la version et les fichiers.
pt.Incompatible=É necessária a instalação completa do CadStudio com núcleo @@CORE@@ na pasta padrão. Confira a versão e os arquivos.
ar.Incompatible=يتطلب التحديث تثبيت CadStudio بالكامل مع الإصدار الأساسي @@CORE@@ في المجلد الافتراضي. تحقق من الإصدار والملفات.
ru.Current=Уже установлена эта или более новая версия модуля.
en.Current=The same or a newer module version is already installed.
de.Current=Diese oder eine neuere Modulversion ist bereits installiert.
es.Current=Ya está instalada esta versión del módulo o una más reciente.
fr.Current=Cette version du module ou une version plus récente est déjà installée.
pt.Current=Esta versão do módulo ou uma mais recente já está instalada.
ar.Current=هذا الإصدار أو إصدار أحدث من الوحدة مثبت بالفعل.
ru.CloseAutoCAD=Не удалось подтвердить, что AutoCAD закрыт. Сохраните чертежи и закройте все окна AutoCAD.
en.CloseAutoCAD=Could not confirm AutoCAD has closed. Save your drawings and close all AutoCAD windows.
de.CloseAutoCAD=AutoCAD ist möglicherweise noch geöffnet. Speichern Sie die Zeichnungen und schließen Sie alle AutoCAD-Fenster.
es.CloseAutoCAD=No se confirmó el cierre de AutoCAD. Guarde los dibujos y cierre todas las ventanas de AutoCAD.
fr.CloseAutoCAD=Impossible de confirmer la fermeture d’AutoCAD. Enregistrez les dessins et fermez toutes les fenêtres AutoCAD.
pt.CloseAutoCAD=Não foi possível confirmar o fechamento do AutoCAD. Salve os desenhos e feche todas as janelas do AutoCAD.
ar.CloseAutoCAD=تعذر تأكيد إغلاق AutoCAD. احفظ الرسومات وأغلق كل نوافذ AutoCAD.
ru.Failed=Не удалось проверить установленные файлы. Повторите установку.
en.Failed=Installed files could not be verified. Run Setup again.
de.Failed=Die installierten Dateien konnten nicht geprüft werden. Wiederholen Sie die Installation.
es.Failed=No se pudieron verificar los archivos instalados. Repita la instalación.
fr.Failed=Impossible de vérifier les fichiers installés. Relancez l’installation.
pt.Failed=Não foi possível conferir os arquivos instalados. Repita a instalação.
ar.Failed=تعذر التحقق من الملفات المثبتة. أعد التثبيت.

[Files]
@@FILES@@

[Code]
function FileAttributes(path: String): LongWord;
  external 'GetFileAttributesW@kernel32.dll stdcall';

function InstallFolder(Param: String): String;
begin
  Result := ExpandConstant('{commonpf64}\Autodesk\ApplicationPlugins\CadStudio.bundle');
end;

function SafeFile(path: String): Boolean;
var
  attrs: LongWord;
  parent: String;
begin
  Result := False;
  if not FileExists(path) then exit;
  repeat
    attrs := FileAttributes(path);
    { Refuse missing targets and reparse points, including parent directories. }
    if (attrs and $400) <> 0 then exit;
    parent := ExtractFileDir(path);
    if (parent = '') or (parent = path) then break;
    path := parent;
  until False;
  Result := True;
end;

function AutoCADClosed: Boolean;
var
  locator, wmi, procs: Variant;
begin
  Result := False;
  try
    locator := CreateOleObject('WbemScripting.SWbemLocator');
    wmi := locator.ConnectServer('.', 'root\CIMV2');
    procs := wmi.ExecQuery('SELECT ProcessId FROM Win32_Process WHERE Name="acad.exe"');
    Result := procs.Count = 0;
  except
    Log('AutoCAD process status unavailable. Module update blocked.');
  end;
end;

function ParseVersion(s: String; var a, b, c: Integer): Boolean;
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

function ValidInstall(target: String; var newer: Boolean): Boolean;
var
  core, current: AnsiString;
  marker: String;
  a, b, c, x, y, z: Integer;
begin
  Result := False;
  if not SafeFile(target + '\PackageContents.xml') then exit;
  if not SafeFile(target + '\Contents\app\server.py') then exit;
  marker := target + '\CadStudio.version';
  if not SafeFile(marker) then exit;
  if not LoadStringFromFile(marker, core) then exit;
  if core <> '@@CORE@@' then exit;
@@PRECHECK@@
  marker := target + '\Contents\modules\@@MODULE@@.version';
  if not LoadStringFromFile(marker, current) then exit;
  if not ParseVersion(String(current), a, b, c) then exit;
  if not ParseVersion('@@VERSION@@', x, y, z) then exit;
  newer := (x > a) or ((x = a) and ((y > b) or ((y = b) and (z > c))));
  Result := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  target: String;
  test, newer: Boolean;
begin
  Result := CustomMessage('Incompatible');
  target := ExpandConstant('{app}');
  test := ExpandConstant('{param:STAGE|0}') = '1';
  if test then begin
    { Only a non-elevated, opted-in QA copy. No integration with any AutoCAD profile. }
    if IsAdminInstallMode or IsAdmin then exit;
    if CompareText(ExtractFileName(target),'CadStudio.bundle') <> 0 then exit;
    if Pos('\applicationplugins\', Lowercase(target) + '\') > 0 then exit;
    if not SafeFile(target + '\CadStudio.test') then exit;
  end else begin
    if not IsAdminInstallMode then exit;
    if CompareText(target,InstallFolder('')) <> 0 then exit;
    if not AutoCADClosed then begin
      Result := CustomMessage('CloseAutoCAD');
      exit;
    end;
  end;
  if not ValidInstall(target, newer) then exit;
  if not newer then begin
    Result := CustomMessage('Current');
    exit;
  end;
  Result := '';
end;

procedure CheckFile(relative, digest: String);
begin
  if CompareText(GetSHA256OfFile(ExpandConstant('{app}\') + relative), digest) <> 0 then
    RaiseException(CustomMessage('Failed'));
end;

procedure VerifyPayload;
begin
@@VERIFY@@
end;
