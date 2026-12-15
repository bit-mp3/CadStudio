<div align="center" dir="ltr">

[Русский](../../README.md) · [English](./en.md) · **Deutsch** · [Español](./es.md) · [Français](./fr.md) · [Português](./pt.md) · [简体中文](./zh.md) · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

Planlayout und Lüftungsplanung in AutoCAD für Windows x64

### [CadStudio für Windows herunterladen](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[Befehlsübersicht](./commands-de.md) · [Versionen](https://github.com/bit-mp3/CadStudio/releases)

</div>

![Schriftfeldeditor mit markierter Zelle und Liste der Unterzeichner](../images/de/stamp.png)

Sie möchten den Namen des Prüfers auf zwanzig Blättern ändern? Öffnen Sie **Schriftfelder**, klappen Sie **Blätter** auf und markieren Sie die Blätter. Ändern Sie den Namen in der Vorschau und klicken Sie auf **Auf Blätter anwenden**. **Prüfen Sie vor der Bestätigung die ganze Zeile.** Leere Felder löschen vorhandene Einträge. [Felder für die Sammeländerung auswählen (Russisch)](../commands.md#как-обновить-несколько-штампов)

## Sprache der Oberfläche

Ab CadStudio 1.6 stehen beim ersten Start elf Sprachen zur Wahl. Später ändern Sie die Sprache neben dem Suchfeld der Palette. Der native Palettentitel wird beim nächsten Start von AutoCAD aktualisiert.

Mit der Globus-Schaltfläche wechseln Sie die Sprache während der Arbeit. Die Einstellung wird lokal für Ihr Windows-Konto gespeichert und funktioniert offline. Suchen Sie nach dem übersetzten oder russischen Namen oder dem AutoCAD-Befehlscode. Schriftfeldinhalte, Layernamen und Blocknamen in der DWG bleiben unverändert.

Das Installationsprogramm gibt es auf Russisch, Englisch, Deutsch, Spanisch, Französisch, brasilianischem Portugiesisch und Arabisch. Die AutoCAD-Multifunktionsleiste (CUIX) und AutoLISP-Eingabeaufforderungen bleiben russisch. Einzelne Meldungen können auf Englisch oder Russisch erscheinen.

## Zeichnungsnorm und Sprache

In **Zeichnungsrahmen** oder **Schriftfelder** lassen sich **Zeichnungsnorm** und **Zeichnungssprache** getrennt wählen. So können Sie etwa US-Formate (ANSI A-E) mit französischer Beschriftung kombinieren. Die Vorschau und die DWG zeigen vorgegebene Bezeichnungen wie „Entworfen“ und „Geprüft“ in der gewählten Sprache. Namen und eigene Projekttexte bleiben unverändert.

Bei einem neuen, leeren Entwurf bestimmt die Sprache der Oberfläche die Standardvorlage. Russisch wählt SPDS, Chinesisch eine Vorlage auf Grundlage von GB/T und alle anderen Sprachen die internationale ISO-Vorlage. Für Brasilien und die USA gibt es eigene Papiereinstellungen. Mehrere Länder verwenden dieselbe ISO-Vorlage. Prüfen Sie die Vorlage anhand der Projektvorgaben. [Normen und Quellen (Russisch)](../drawing-standards.md)

Ab AutoCAD 2021 benötigen übersetzte Überschriften in den integrierten AutoLISP-Tabellen den Unicode-Modus (`LISPSYS` auf `1` oder `2`).

## Kompatibilität

Ein Installationsprogramm für die Vollversion von AutoCAD unter Windows 10 oder 11 x64. Prüfen Sie vorab, ob Ihre AutoCAD-Version unter Ihrem Windows läuft.

| AutoCAD | CadStudio öffnen |
| --- | --- |
| 2015-2027 | Das Setup installiert für jeden Jahrgang eine eigene Bibliothek. Öffnen Sie eine DWG und wählen Sie in der Multifunktionsleiste die Registerkarte **Чертежи**. |
| 2012-2014 | AutoLISP öffnet den Editor über der Zeichnung. Fehlt die Registerkarte, laden Sie `Start.lsp` manuell. |
| 2010-2011 | Laden Sie `Start.lsp` manuell, um die Palette und die Multifunktionsleiste einzubinden. |
| 2007-2009 | Nach dem manuellen Laden stehen Palette und Befehle zur Verfügung. Die Registerkarte **Чертежи** gibt es hier nicht. |

In AutoCAD 2027 haben wir die Verbindung und Befehle in der Core Console getestet. Für 2007-2026 haben wir Dateiauswahl und Komponenten ohne AutoCAD geprüft. Ein vollständiger Installations- und Fenstertest in AutoCAD steht noch aus. [Testergebnisse nach Version (Russisch)](../build.md#проверки)

Für AutoCAD 2007-2024 ist .NET Framework 4.8 erforderlich. Für russische Texte in AutoCAD 2007-2020 muss die Windows-Systemcodepage Windows-1251 sein.

AutoCAD LT, macOS, Webbrowser, 32-Bit-Windows und AutoCAD vor 2007 werden nicht unterstützt. [Autodesk-Programmierschnittstellen](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## Installation

1. Speichern Sie die Zeichnungen, schließen Sie AutoCAD und laden Sie [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe) herunter. Die Datei ist nicht digital signiert. Vergleichen Sie vor dem Start die Prüfsumme mit dem veröffentlichten [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt)-Wert.
2. Starten Sie die EXE und klicken Sie auf Installieren. Sie benötigen Administratorrechte und [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). Python ist enthalten. Für CadStudio brauchen Sie weder ein Konto noch ein Abonnement.
3. Starten Sie eine einzelne AutoCAD-Instanz und öffnen Sie eine Kopie einer DWG. Geben Sie `CADSTUDIOPALETTE` ein, falls die Palette geschlossen ist.

### Erweiterung manuell laden

Geben Sie `APPLOAD` ein, fügen Sie den Pfad im Dateidialog ein und klicken Sie auf Laden.

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

Sie finden den Ordner auch im Windows-Startmenü unter CadStudio. Der Lader ist für 2007-2020 vorgesehen. Ist ein Befehl in einer anderen DWG unbekannt, laden Sie die Datei für diese Zeichnung erneut. Die globalen Sicherheitseinstellungen bleiben unverändert.

## Das erste Blatt anlegen

<img src="../images/de/palette.png" align="right" width="270" alt="Palette mit Befehlssuche">

Öffnen Sie unter **Gestaltung** den Eintrag **Zeichnungsrahmen**. Wählen Sie Papierformat und Ausrichtung. Für einen Rahmen ohne Schriftfeld lassen Sie **Schriftfeld mit Rahmen einfügen** deaktiviert.

Aktivieren Sie die Option, um Objektname, Planungsphase und Blattnummer einzugeben. Schalten Sie beim nächsten Blatt die Datenübernahme und automatische Nummerierung ein. Dann ändern Sie nur noch den Blatttitel.

Klicken Sie unter **Schriftfelder** auf eine Zelle der Vorschau. Ändern Sie Funktionen, verschieben Sie Zeilen und speichern Sie Gruppen von Unterzeichnern.

Die Suche findet auch Teile des Befehlsnamens, etwa **Nummerierung**. Wartet AutoCAD auf einen Punkt oder eine Objektauswahl, schließen Sie den Vorgang ab oder klicken Sie auf **Befehl abbrechen**.

<br clear="right">

[Blatt einrichten (Russisch)](../commands.md#лист-с-рамкой) · [Schriftfeldeditor (Russisch)](../commands.md#редактор-штампа)

| Zeichnungsrahmen | Blattliste |
| --- | --- |
| ![Papierformat, Ausrichtung und Ränder](../images/de/frame.png) | ![Blattnamen und Nummern prüfen](../images/de/book.png) |

## Lüftung und Raumflächen

Prüfen Sie ein bekanntes Maß. Eine Modelleinheit muss einem Millimeter entsprechen. Wählen Sie in **Raumfläche** die Raumbegrenzung, die Wandachsen oder beide Konturen aus. Vergleichen Sie die lichte Fläche mit der Fläche bis zu den Wandachsen und setzen Sie die Beschriftung im Plan.

Das Aufmaß lässt sich direkt aus **Wohnungslüftung** öffnen. Geben Sie die Wohnungsdaten ein, speichern Sie die Liste als CSV und übergeben Sie den Volumenstrom an **Kanalbemessung**.

Zeichnen Sie die Kanalachse als offene Polylinie oder einzelne Linien. Markieren Sie die Achse, öffnen Sie **Trasse nach Achse** und klicken Sie auf **Achsen lesen**. Prüfen Sie den Querschnitt, richten Sie die Auslässe ein und wählen Sie **Zeichnen**.

### Unterschiedliche Gitter an einem Kanalstrang

Wählen Sie den Stil **Detailliert** und unter **Auslässe** eine Nummer in der Vorschau. Pro Auslass stehen fünf Symbole oder ein Block aus der aktuellen DWG zur Wahl. Stellen Sie Drehwinkel und Maßstab ein. Die Nummern erscheinen nur in der Vorschau.

| Teile | Auslässe |
| --- | --- |
| ![Fünf Symbole für Lüftungsbauteile](../images/de/nodes.png) | ![Block aus der Zeichnung am dritten Auslass](../images/de/outlets.png) |

Für einen Block aus einer separaten Datei wählen Sie unter **Teile** den Eintrag **DWG-Datei**. [Beispiel mit drei Blöcken (Russisch)](../../sheet-studio/Вентиляция.md#как-поставить-разные-блоки-на-одной-трассе)

### Trassen prüfen

Öffnen Sie **Trassenprüfung**. Wählen Sie für CadStudio-Kanäle **Lüftungsnetz** und klicken Sie auf **Prüfen**. Für Rohre markieren Sie die Achsen im Modellbereich und wählen **Gewählte Achsen**. Legen Sie Vor- und Rücklauf auf separate Layer.

Die Liste zeigt Lücken, Überlagerungen und Höhenunterschiede an Verbindungen. Geben Sie für Wanddurchführungen den Wandlayer an. Markieren Sie eine Zeile und klicken Sie auf **Im Plan**, um die Stelle zu vergrößern. **Vorige Ansicht** stellt die vorherige Ansicht wieder her.

![Eine Lücke von 12 mm in der Ergebnisliste](../images/de/check.png)

Die Prüfung ändert die Geometrie nicht. Kontrollieren Sie Höhen und Öffnungen an Wanddurchführungen selbst. Wiederholen Sie die Prüfung nach Änderungen. [Grenzen der Prüfung (Russisch)](../../sheet-studio/Вентиляция.md#проверка-трасс)

### Aufmaß und Bemessung

| Raumfläche | Wohnungslüftung | Trasse nach Achse |
| --- | --- | --- |
| ![Zwei Begrenzungen eines Raums](../images/de/area.png) | ![Volumenströme je Wohnung](../images/de/air.png) | ![Einstellungen des Kanalverlaufs](../images/de/route.png) |

Aus Volumenstrom und Geschwindigkeit ergibt sich ein vorläufiger Querschnitt. Prüfen Sie Druckverlust, Schall und Projektvorgaben gesondert. Die automatische Axonometrie für Lüftungsanlagen ist deaktiviert.

[Aus einer Polylinie einen Kanal erstellen (Russisch)](../commands.md#от-полилинии-до-воздуховода) · [Anleitung zur Lüftung (Russisch)](../../sheet-studio/Вентиляция.md)

## Werkzeuge im Überblick

Die Multifunktionsleiste enthält 73 Einträge einschließlich der Palettenschaltfläche. Die Palettensuche findet sieben weitere Werkzeuge für Lüftung und Aufmaß. [Befehlsübersicht](./commands-de.md)

- **Beschriftung und Gestaltung**. Mit Nummerierung kopieren, bemaßen, Texte ausrichten sowie Rahmen, Schriftfelder, Tabellen und Listen anlegen.
- **Bearbeitung und Hilfsmittel**. Polylinien bearbeiten, Blöcke ersetzen, Objekte gemeinsam transformieren sowie Layer, Layouts und Zeichenreihenfolge verwalten.
- **Berechnung, Bauteile und Zeichnungen**. Längen und Flächen summieren, Bewehrung und Matten berechnen, Positionen und Stücklisten verwalten, Achsen, Höhen, Führungen und Ansichtsfenster einfügen und als PDF plotten.

[Eigener Katalog (Russisch)](../../sheet-studio/catalog/README.md)

## Aktualisieren oder deinstallieren

### Update-Center

In Version 1.8.1 passen sich die Werkzeuge der Fenstergröße an. Der Kanalquerschnitt zeigt die Maße an. Für neue Beschriftungen wählt CadStudio je nach Zeichnungsprofil und Schrift eine in Windows installierte Schriftart. Das Paket enthält keine Schriftarten.

Für **CadStudio 1.8.1** ist das vollständige Installationspaket erforderlich. Öffnen Sie in Version 1.7.0 das Update-Center über das Symbol im Windows-Infobereich. Laden Sie bei früheren Versionen das vollständige Paket über den Link oben herunter. Das Symbol im Windows-Infobereich erscheint beim Start des Editors in AutoCAD und bleibt nach dem Schließen von AutoCAD sichtbar. Sie erreichen das Fenster auch über **Start > CadStudio > CadStudio Update-Center**.

1. CadStudio sucht einmal täglich auf GitHub nach Updates. Zeichnungsdaten werden dabei nicht übertragen. Sie können **Täglich prüfen** deaktivieren und jederzeit auf **Updates suchen** klicken.
2. Wählen Sie **Blätter und Schriftfelder**, **Lüftung**, **Raumflächen** oder **Sprachen**. Mit **Herunterladen** speichern Sie das gewählte Installationsprogramm für die Offline-Installation. Änderungen an gemeinsamen Komponenten erfordern das Gesamtpaket.
3. Speichern Sie Ihre Zeichnungen und schließen Sie AutoCAD. Klicken Sie auf **Installieren**, gewähren Sie unter Windows Administratorrechte und bestätigen Sie die Installation.

CadStudio prüft die RSA-Signatur des Manifests und die SHA-256-Prüfsumme jedes Pakets. Die EXE-Dateien haben keine Authenticode-Signatur.

### Ältere Versionen, Einstellungen und Deinstallation

Beim Update von `1.1.2` kann das Setup anbieten, den bisherigen Ordner als Sicherung zu verschieben. Bestätigen Sie den Vorgang, um fortzufahren. Bei zwei Kopien verschieben Sie die überzählige aus `ApplicationPlugins`.

Einstellungen und Entwürfe liegen in `%LOCALAPPDATA%\SheetStudio`. Der Editor nutzt den lokalen Port 8766. Ist er belegt, speichern Sie die Arbeit in der anderen Instanz und schließen Sie diese.

Schließen Sie AutoCAD und entfernen Sie CadStudio über die installierten Apps in Windows. Eine manuell geladene Multifunktionsleiste entladen Sie mit `CUIUNLOAD`.

## Hilfe

[Aus dem Quellcode erstellen (Russisch)](../build.md) · [Fehler melden](https://github.com/bit-mp3/CadStudio/issues/new)

Geben Sie AutoCAD-Version, Update-Nummer und den Schritt an, bei dem der Fehler auftritt. Entfernen Sie persönliche Daten und Projektzeichnungen aus den Beispielen.
