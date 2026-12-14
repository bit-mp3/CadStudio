# Сборка CadStudio 1.4.0

[На главную](../README.md) · [Команды](commands.md) · [Готовый установщик](https://github.com/bit-mp3/CadStudio/releases/latest)

## Как AutoCAD выбирает файлы

В одном установщике лежат разные сборки. Файл `PackageContents.xml` связывает каждый выпуск AutoCAD с его меню и библиотекой. Номера выпусков и версии .NET приведены в [таблице Autodesk](https://help.autodesk.com/cloudhelp/2027/ENU/AutoCAD-Customization/files/GUID-A6C680F2-DE2E-418A-A182-E4884073338A.htm).

| AutoCAD | Что загружается |
| --- | --- |
| 2007-2009 | Через `APPLOAD` и `Start.lsp` доступны команды AutoLISP и окно редактора. Ленты CUIx нет. |
| 2010-2011 | Тот же загрузчик подключает ещё и меню CUIx. |
| 2012-2014 | В пакете есть запись для каждой версии. Если AutoCAD пропустил пакет, используйте `Start.lsp`. |
| 2015-2020 | Отдельная DLL под API каждого года и .NET Framework 4.8. Меню берётся из папки `Contents/legacy`. |
| 2021-2024 | Для каждого выпуска есть своя DLL под .NET Framework 4.8 и своя версия CUIx. LISP в UTF-8. |
| 2025-2026 | DLL под .NET 8 для API 25.0 и 25.1. Обновления AutoCAD могут менять версию .NET. |
| 2027 | DLL под API 26.0 и .NET 10. Файлы этой версии лежат в корне `Contents`. |

В выпусках до 2015 года за окна отвечает `CadStudio.Window.exe`. AutoLISP передаёт ему идентификатор окна AutoCAD. Параметры листа и объекты чертежа редактор читает через ActiveX. Если старая версия не знает `PostCommand`, команды идут через `SendCommand`.

Выпуски до 2021 года читают русский текст из файлов Windows-1251. Для них создаётся отдельный каталог изделий, чтобы записи в двух кодировках не смешивались. При ручной загрузке меню можно отключить через `CUIUNLOAD`.

Редактор из установщика слушает `127.0.0.1:8766`. Он проверяет, какой экземпляр AutoCAD его запустил. Если редактор уже работает с другим экземпляром, панель предупредит об этом. Из исходников можно отдельно запустить `sheet-studio/server.py` на порту 8765. Файлы CMD в исходниках открывают отдельные окна для разработки.

## Сборка из PowerShell

На Windows x64 установите .NET SDK 10, .NET Framework 4.8, Python 3.13 x64 и Inno Setup 6 с русским языковым файлом. Для тестов исходников нужен pywin32. Сборка загружает зависимости с NuGet, python.org и files.pythonhosted.org. Начните в корне репозитория с пустой папкой `build`.

```powershell
$ErrorActionPreference = 'Stop'
foreach ($year in 2015..2027) {
    $target = if ($year -eq 2027) { 'out' } else { "out$year" }
    ./packaging/build-native.ps1 -Year $year -OutputDirectory "build/native/$target"
}
$wv = Join-Path $HOME '.nuget/packages/microsoft.web.webview2/1.0.2903.40'
./packaging/build-window.ps1 -OutputDirectory build/native/compat -WebView $wv
python -B packaging/bundle.py --dest build/CadStudio.bundle --cache build/downloads --native build/native --webview $wv
if ($LASTEXITCODE) { throw 'Bundle build failed' }
python -B packaging/check-bundle.py build/CadStudio.bundle
if ($LASTEXITCODE) { throw 'Bundle checks failed' }
ISCC.exe "/DBundle=$PWD\build\CadStudio.bundle" "/O$PWD\build" packaging\CadStudio.iss
if ($LASTEXITCODE) { throw 'Installer build failed' }
Get-FileHash ./build/CadStudio-Setup-x64.exe -Algorithm SHA256
```

Если NuGet хранит пакеты в другом месте, поменяйте `$wv`. Скрипты сверяют контрольные суммы архивов Python и pywin32 и проверяют подписи библиотек WebView2. Файлы лицензий входят в комплект. Сам установщик не подписан.

Чтобы изменить ленту, обновите исходные модули LISP и `sheet-studio/ribbon_map.py`. Команда `python sheet-studio/build_ribbon.py sheet-studio/AutoCAD/CadStudio.cuix build/ribbon` создаст меню, LISP и список команд. Проверьте их перед заменой файлов в `sheet-studio/AutoCAD`. Совместимые копии создаёт `packaging/legacy_menu.py` во время сборки.

## Проверки

```powershell
Push-Location sheet-studio
python -B -m unittest discover -s tests
python -B -m unittest discover -s catalog
Pop-Location
python -B -m unittest discover -s packaging
./packaging/check-native.ps1 -Bundle ./build/CadStudio.bundle
```

Для последней команды понадобятся среды .NET Desktop 8 и 10 и .NET Framework 4.8. Скрипт проверяет сборки в отдельных процессах. Он не запускает AutoCAD.

| Что проверяли | Результат для 1.4.0 |
| --- | --- |
| Исходники | Прошли 300 тестов редактора и ленты, пять тестов каталога и пять тестов упаковки. В чистой копии один тест обновления пропускается, ему нужна предыдущая установка. |
| EXE | В тестовой папке с пробелами и кириллицей все 229 файлов после распаковки совпали с исходной сборкой по SHA-256. Пока не проверяли, как установщик переносит прежнюю версию и записывает файлы в Program Files. |
| Палитра | Для 13 библиотек прошли 15 проверок в разных средах .NET. Тест сверяет API и проверяет, как открываются инструменты и выбирается процесс AutoCAD. |
| Старые выпуски | При подстановке номеров версий с 2007 по 2020 год загрузчик выбрал нужные файлы во всех 14 случаях. Для совместимого окна проверены адреса инструментов и параметры запуска. |
| Служба и интерфейс | Проверили отправку 72 команд на имитации документа, сохранение черновика и завершение службы. В Edge на демонстрационных данных проверили поиск, листы, штамп, расчёт воздухообмена, обмер, выбор выходов и смешанную разводку с блоком из DWG. |
| AutoCAD 2027 | В открытом чертеже прочитали семь определений блоков через ActiveX. В Core Console сохранили и заново открыли тестовый DWG с разными блоками на трёх выходах. Все 48 объектов совпали. Для записи через консоль использовали `entmake`, для проверки отмены импорта имитировали ActiveX. Вставку с выбором точки в рабочем окне ещё не проверяли. В предыдущей версии в Core Console проверили регистрацию 72 команд, расчёты и ошибочный ввод. Четыре полилинии сохранились после повторного открытия тестового DWG. При построении тест заменял вызовы COM для отмены действий. |

Для AutoCAD 2027 с установленной копией этой версии есть команда `python packaging/check-cad.py --cad "путь к accoreconsole.exe" --template "путь к чистому acadiso.dwt"`. Она сверяет ленту и LISP с исходниками и работает с копией шаблона.

## Что проверить на рабочем месте

Сначала откройте копию чертежа. После перезапуска AutoCAD проверьте палитру и ленту. Создайте лист с рамкой и штампом, проверьте номер и поля на распечатке в PDF. Контур видового экрана на печати появляться не должен.

Затем откройте «Воздухообмен квартир». Введите площадь, вызовите обмер и вернитесь к расчёту. Убедитесь, что значение сохранилось. Постройте воздуховод по полилинии, отмените действие и проверьте чертёж после повторного открытия.
