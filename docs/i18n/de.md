<div align="center" dir="ltr">

[Русский](../../README.md) · [English](./en.md) · **Deutsch** · [Español](./es.md) · [Français](./fr.md) · [Português](./pt.md) · [简体中文](./zh.md) · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

Planerstellung und Gebäudetechnik für AutoCAD und nanoCAD 25 unter Windows x64

### [CadStudio für Windows herunterladen](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[Befehlsübersicht](./commands-de.md) · [Versionen](https://github.com/bit-mp3/CadStudio/releases) · [Bebilderte Anleitung · PDF](https://github.com/bit-mp3/CadStudio/releases/download/v3.0.0/CadStudio-3.0.0-Guide-DE.pdf)

</div>

CadStudio 3.0 vereint Lüftung, Wasserversorgung, Entwässerung und Heizung in einem Modell. Prüfen Sie Kollisionen, übernehmen Sie Luftmengen in die Heizlastberechnung und geben Sie eine gemeinsame Stückliste aus. nanoCAD 25 erhält eine eigene Palette.

> Die Abbildungen zeigen den aktualisierten Quellstand mit übersetzten Beispieldaten. In den ursprünglichen Installationspaketen 3.0.0 erscheinen einzelne Texte noch auf Russisch. Eigene Einträge in der DWG bleiben erhalten.

![Fachmodell · Kollisionen](../images/de/model.png)

**Projekt → Fachmodell → Beispiel**

Öffnen Sie unter Projekt das Fachmodell und dann das Beispiel. Wechseln Sie zwischen Grundriss und Axonometrie. Blenden Sie eines der vier Systeme aus und verfolgen Sie die Leitungen durch beide Räume.

Wählen Sie die dritte Kollision. Der Abstand beträgt 13,98 mm bei geforderten 50 mm. Die ersten beiden Paare überschneiden sich. Berücksichtigen Sie bei Rohren die Wanddicke und Dämmung als Radiuszuschlag.

## Sprache der Oberfläche

Wählen Sie über die Weltkugel an der Suche eine von elf Sprachen. Starten Sie AutoCAD neu, um den Titel der Palette zu aktualisieren.

Die Einstellung wird lokal für Ihr Windows-Konto gespeichert und funktioniert offline. Suchen Sie nach dem übersetzten oder russischen Namen oder dem AutoCAD-Befehlscode. Schriftfeldinhalte, Layernamen und Blocknamen in der DWG bleiben unverändert.

![Sprache der Oberfläche](../images/de/languages.png)

Das Installationsprogramm gibt es auf Russisch, Englisch, Deutsch, Spanisch, Französisch, brasilianischem Portugiesisch und Arabisch. Die AutoCAD-Multifunktionsleiste (CUIX) und AutoLISP-Eingabeaufforderungen bleiben russisch. Einzelne Meldungen können auf Englisch oder Russisch erscheinen.

## Kompatibilität

Ein Installationsprogramm für die Vollversion von AutoCAD unter Windows 10 oder 11 x64. Prüfen Sie vorab, ob Ihre AutoCAD-Version unter Ihrem Windows läuft.

| CAD | CadStudio öffnen |
| --- | --- |
| AutoCAD 2015-2027 | Das Setup wählt die passende Bibliothek. Öffnen Sie eine DWG und geben Sie `CADSTUDIOPALETTE` ein. |
| AutoCAD 2012-2014 | AutoLISP öffnet den Editor über der Zeichnung. Fehlt die Registerkarte, laden Sie `Start.lsp` manuell. |
| AutoCAD 2010-2011 | Laden Sie `Start.lsp` manuell, um die Palette und die Multifunktionsleiste einzubinden. |
| AutoCAD 2007-2009 | Laden Sie `Start.lsp` manuell, um Palette und Befehle zu nutzen. Diese Versionen haben keine CadStudio-Registerkarte. |
| nanoCAD 25 x64 | Öffnen Sie eine DWG in einer einzigen Instanz von nanoCAD 25 x64. Starten Sie **CadStudio nanoCAD** über das Windows-Startmenü. Wählen Sie Objekte und lesen Sie sie nach Änderungen erneut ein. Die Palette benötigt .NET Framework 4.8. |

Für AutoCAD 2007-2024 ist .NET Framework 4.8 erforderlich. Für russische Texte in AutoCAD 2007-2020 muss die Windows-Systemcodepage Windows-1251 sein.

AutoCAD LT, macOS, Webbrowser, 32-Bit-Windows und AutoCAD vor 2007 werden nicht unterstützt. [Autodesk-Programmierschnittstellen](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## Installation

Aktualisieren Sie 1.8.1 direkt mit dem vollständigen Installationspaket. Der gemeinsame Kern hat sich geändert. Speichern Sie Ihre Arbeit und schließen Sie beide CAD-Programme und die Palette. Beenden Sie bei manueller Installation zuerst CadStudio im Infobereich. Die vier Modulpakete benötigen einen kompatiblen Kern.

1. Speichern Sie die Zeichnungen, schließen Sie AutoCAD und laden Sie [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe) herunter. Die Datei ist nicht digital signiert. Vergleichen Sie vor dem Start die Prüfsumme mit dem veröffentlichten [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt)-Wert.
2. Starten Sie die EXE und klicken Sie auf Installieren. Sie benötigen Administratorrechte und [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). Python ist enthalten. Für CadStudio brauchen Sie weder ein Konto noch ein Abonnement.
3. Starten Sie eine einzelne AutoCAD-Instanz und öffnen Sie eine Kopie einer DWG. Geben Sie `CADSTUDIOPALETTE` ein, falls die Palette geschlossen ist.

### Erweiterung manuell laden

Geben Sie `APPLOAD` ein, fügen Sie den Pfad im Dateidialog ein und klicken Sie auf Laden.

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

Sie finden den Ordner auch im Windows-Startmenü unter CadStudio. Der Lader ist für 2007-2020 vorgesehen. Ist ein Befehl in einer anderen DWG unbekannt, laden Sie die Datei für diese Zeichnung erneut. Die globalen Sicherheitseinstellungen bleiben unverändert.

### nanoCAD 25 x64

Einstellungen und Verlauf sind von AutoCAD getrennt. Übertragen Sie Berechnungen per JSON und lesen Sie die Geometrie für eine neue DWG-Verknüpfung erneut ein. Bereiten Sie Achsen und Blöcke in der Zeichnung vor. AutoLISP, AutoCAD-Menüband, Trassierung nach Punkten und externe DWG-Blockbibliotheken stehen hier nicht zur Verfügung.

![nanoCAD 25 · Wasserversorgung](../images/de/nano-water.png)

## Neuerungen seit 1.8.1

### 3.0 · Fachmodell

Prüfen Sie die Zuordnung der Luftauslässe. Übernehmen Sie unter Räume die Zuluftmenge für das Wohnzimmer. Die Änderung von 45 auf 120 m³/h erhöht die Gesamtlast von 2.173,05 auf 3.278,55 W und die Gliederzahl von 18 auf 27. Prüfen Sie Außenluftanteil und Wärmerückgewinnung vor dem Speichern.

![Luftstrom übernehmen](../images/de/model-review.png)

Pro Zeichnung bleiben die letzten zehn Versionen erhalten. Beim Wiederherstellen entsteht eine neue Version. Fügen Sie die Stückliste in die DWG ein oder exportieren Sie eine Excel-Datei mit sieben Blättern. Eine JSON-Kopie ist unabhängig.

Die Prüfung umfasst gerade Abschnitte und Heizkörper. Prüfen Sie Wände, Bauwerk, Formstücke und Heizkörperanschlüsse separat. Ordnen Sie Punkte an Raumgrenzen von Hand zu.

### 3.0 · CADBereit

Exportieren Sie das exakte Modell als `.ap` oder eine Kopie mit Plänen und Axonometrien. Prüfen Sie Übergänge und Sohlhöhen vor der Freigabe. Importieren Sie `report.json` als neues Modell oder aktualisieren Sie nach dem Abgleich von Geometrie und Querschnitten nur die Volumenströme.

![CADBereit · AP](../images/de/model-cadbereit.png)

In S1 wechselt der Durchmesser auf N3-N4 von 160 auf 180 mm. Der Übergang wird nur in der exportierten Kopie auf 450 mm Abstand zum T-Stück verschoben.

### 2.3 · Wärmeverluste und Heizkörper

Erfassen Sie die Räume. Kontrollieren Sie Wandmaße, Fenster, Temperaturen und U-Werte. Vergleichen Sie Transmissions- und Lüftungsverluste, Heizkörperleistung und Gliederzahl.

Prüfen Sie Einbauabstände und den Druckverlust paralleler Stränge. Platzieren Sie Heizkörper in der DWG und exportieren Sie den Excel-Bericht mit sechs Blättern.

| Wärmeverluste und Heizkörper | Wände und Fenster |
| --- | --- |
| ![Wärmeverluste und Heizkörper](../images/de/heating.png) | ![Wände und Fenster](../images/de/heat-wall.png) |

Vor der Übernahme des Luftvolumenstroms sind im Wohnzimmer 11 und im Arbeitszimmer 7 Glieder nötig. Über dem Grundriss steht die Summe von 18 Gliedern.

### 2.2 · Wasserversorgung

Prüfen Sie für V1, T3 und T4 Einspeisung, Höhen, Entnahmestellen, Volumenströme, Innendurchmesser und Verluste. Ermitteln Sie Förderstrom und Förderhöhe für die Pumpenwahl.

Vergleichen Sie den Betriebspunkt mit der Pumpenkennlinie. Fügen Sie Daten aus Excel ein oder laden Sie CSV oder TSV. Prüfen Sie Einsatzbedingungen und Herstellerkennlinie vor der Bestellung.

| Wasserversorgung | Pumpenkennlinie |
| --- | --- |
| ![Wasserversorgung](../images/de/water.png) | ![Pumpenkennlinie](../images/de/pump-curve.png) |

Bei 1,872 m³/h sind im Beispiel 14,552 m Förderhöhe erforderlich. Die Kennlinie zeigt 19,58 m. Prüfen Sie die Differenz von 5,028 m.

### 2.2 · Entwässerung

Prüfen Sie bei K1 und K2 Gefälle, Sohlhöhen, Füllungsgrad, Geschwindigkeiten und Abstürze. Fallleitungen separat nachweisen. Setzen Sie Anschlussblöcke und erstellen Sie 3D-Sohllinien mit Plangefälle. Prüfen Sie die Axonometrie.

| Entwässerung | Axonometrie |
| --- | --- |
| ![Entwässerung](../images/de/drain.png) | ![Entwässerung · Axonometrie](../images/de/drain-axon.png) |

Verfolgen Sie den Duschanschluss von N9 (+3.194 m) bis N1 (+0.000 m). Die Pfeile weisen zur Fallleitung.

### 2.1 · Druckverlust und Stückliste

Lesen Sie die gewählten Achsen ein. Legen Sie Anschluss und Volumenströme fest. Wählen Sie runde oder rechteckige Kanäle. Verfolgen Sie den ungünstigsten Strang und prüfen Sie Geschwindigkeit, Reibungs- und Einzelverluste sowie Druckdifferenzen.

![Axonometrie](../images/de/axon.png)

Prüfen Sie Axonometrie, Längen, Oberflächen, Bögen und T-Stücke. Exportieren Sie die Stückliste nach Excel oder fügen Sie sie in die DWG ein.

| Druckverlust und Stückliste | Stückliste |
| --- | --- |
| ![Druckverlust und Stückliste](../images/de/network.png) | ![Stückliste](../images/de/network-spec.png) |

Verfolgen Sie den ungünstigsten Strang von N1 bis N8. Wählen Sie einen Abschnitt aus und prüfen Sie seine Lage im Schema und seinen Druckverlust.

### 2.0 · Plansatz ausgeben

Mit `CADSTUDIOISSUE` prüfen Sie die Pläne offener Zeichnungen auf Lücken, doppelte Nummern und Ploteinstellungen. Prüfen Sie die Vorschau des verknüpften Planverzeichnisses. Hinweise bleiben erhalten. `CSTSHEETBOOK` öffnet weiterhin den AutoCAD-Dialog `PUBLISH`.

![Plansatz ausgeben](../images/de/release.png)

Exportieren Sie die Schriftfelder der aktiven DWG als XLSX. Ändern Sie zwei Zellen, laden Sie die Datei und prüfen Sie jede Änderung vor dem Übernehmen.

![Änderungen prüfen · Excel](../images/de/excel-review.png)

Wählen Sie eine PDF mit Lesezeichen oder einzelne PDF-Dateien im ZIP-Archiv. Nach Freigabe der ersten Ausgabe lassen sich neu geplottete Seiten vergleichen und nur Änderungen ausgeben. Richten Sie je Plan Papierformat und PDF-Plotter ein. Maximal 100 Pläne und 96 MB je Ausgabe.

### 1.9 · Schriftfelder

Wählen Sie mehrere Pläne und markieren Sie nur die zu ändernden Spalten. Lassen Sie beim Ändern eines Namens Unterschriften und Datum unmarkiert. Vergleichen Sie die Werte vor dem Schreiben. Leere Felder werden übersprungen, das Leeren erfordert eine Bestätigung.

![Schriftfelder · Änderungen prüfen](../images/de/compare-stamps.png)

Mit dem Stern bleiben Befehle auch nach einem Sprachwechsel griffbereit. Entwürfe zum Luftwechsel werden pro DWG gespeichert. Öffnen Sie die Zeichnung erneut oder übertragen Sie einen Entwurf per JSON. Klären Sie Versionskonflikte vor dem Überschreiben.

![Wohnungslüftung](../images/de/air-draft.png)

### 3.0.0 · Prüfungen

Bei belegtem AutoCAD versucht die Palette die Verbindung erneut, ohne Änderungen zu wiederholen. Beim Registerwechsel prüft sie DWG und Layout. Eingebettete Schriften lösen seltener falsche Änderungen aus. Beim Schließen bleibt die letzte Eingabe erhalten.

Für 3.0.0 bestanden 599 automatische Tests. Das Update erhielt die Einstellungen und alle 348 installierten Dateien stimmten mit dem Paket überein. In AutoCAD 2027 und nanoCAD 25 wurden Berechnungen, Schriftfelder, Verzeichnisse, Excel, Druck, Speichern und erneutes Öffnen geprüft. Für ältere AutoCAD-Versionen wurde die Paketauswahl geprüft.

> Arbeiten Sie mit einer DWG-Kopie. Eine Zeichnungseinheit muss einem Millimeter entsprechen. Verwenden Sie verzweigte Netze ohne Schleifen. Prüfen Sie vor der Ausgabe Eingabedaten, Geräte und Ergebnisse der Vorbemessung.

## Zeichnungsnorm und Sprache

In **Zeichnungsrahmen** oder **Schriftfelder** lassen sich **Zeichnungsnorm** und **Zeichnungssprache** getrennt wählen. So können Sie etwa US-Formate (ANSI A-E) mit französischer Beschriftung kombinieren. Die Vorschau und die DWG zeigen vorgegebene Bezeichnungen wie „Entworfen“ und „Geprüft“ in der gewählten Sprache. Namen und eigene Projekttexte bleiben unverändert.

Bei einem neuen, leeren Entwurf bestimmt die Sprache der Oberfläche die Standardvorlage. Russisch wählt SPDS, Chinesisch eine Vorlage auf Grundlage von GB/T und alle anderen Sprachen die internationale ISO-Vorlage. Für Brasilien und die USA gibt es eigene Papiereinstellungen. Mehrere Länder verwenden dieselbe ISO-Vorlage. Prüfen Sie die Vorlage anhand der Projektvorgaben.

Ab AutoCAD 2021 benötigen übersetzte Überschriften in den integrierten AutoLISP-Tabellen den Unicode-Modus (`LISPSYS` auf `1` oder `2`).

## Das erste Blatt anlegen

<img src="../images/de/palette.png" align="right" width="270" alt="Palette mit Befehlssuche">

Öffnen Sie unter **Gestaltung** den Eintrag **Zeichnungsrahmen**. Wählen Sie Papierformat und Ausrichtung. Für einen Rahmen ohne Schriftfeld lassen Sie **Schriftfeld mit Rahmen einfügen** deaktiviert.

Aktivieren Sie die Option, um Objektname, Planungsphase und Blattnummer einzugeben. Schalten Sie beim nächsten Blatt die Datenübernahme und automatische Nummerierung ein. Dann ändern Sie nur noch den Blatttitel.

Klicken Sie unter **Schriftfelder** auf eine Zelle der Vorschau. Ändern Sie Funktionen, verschieben Sie Zeilen und speichern Sie Gruppen von Unterzeichnern.

Die Suche findet auch Teile des Befehlsnamens, etwa **Nummerierung**. Wartet AutoCAD auf einen Punkt oder eine Objektauswahl, schließen Sie den Vorgang ab oder klicken Sie auf **Befehl abbrechen**.

<br clear="right">

![Schriftfeldeditor mit markierter Zelle und Liste der Unterzeichner](../images/de/stamp.png)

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

Für einen Block aus einer separaten Datei wählen Sie unter **Teile** den Eintrag **DWG-Datei**.

### Trassen prüfen

Öffnen Sie **Trassenprüfung**. Wählen Sie für CadStudio-Kanäle **Lüftungsnetz** und klicken Sie auf **Prüfen**. Für Rohre markieren Sie die Achsen im Modellbereich und wählen **Gewählte Achsen**. Legen Sie Vor- und Rücklauf auf separate Layer.

Die Liste zeigt Lücken, Überlagerungen und Höhenunterschiede an Verbindungen. Geben Sie für Wanddurchführungen den Wandlayer an. Markieren Sie eine Zeile und klicken Sie auf **Im Plan**, um die Stelle zu vergrößern. **Vorige Ansicht** stellt die vorherige Ansicht wieder her.

![Eine Lücke von 12 mm in der Ergebnisliste](../images/de/check.png)

Die Prüfung ändert die Geometrie nicht. Kontrollieren Sie Höhen und Öffnungen an Wanddurchführungen selbst. Wiederholen Sie die Prüfung nach Änderungen.

### Aufmaß und Bemessung

| Raumfläche | Wohnungslüftung | Trasse nach Achse |
| --- | --- | --- |
| ![Zwei Begrenzungen eines Raums](../images/de/area.png) | ![Volumenströme je Wohnung](../images/de/air.png) | ![Einstellungen des Kanalverlaufs](../images/de/route.png) |

Aus Volumenstrom und Geschwindigkeit ergibt sich ein vorläufiger Querschnitt.

![Kanalbemessung](../images/de/section.png)

## Werkzeuge im Überblick

[Befehlsübersicht](./commands-de.md) · Suchen Sie nach übersetzter oder russischer Bezeichnung oder nach dem Befehlscode. Das Menüband verwendet russische Namen. Manche Befehle erwarten eine Eingabe in der Befehlszeile.

- **Beschriftung und Gestaltung**. Mit Nummerierung kopieren, bemaßen, Texte ausrichten sowie Rahmen, Schriftfelder, Tabellen und Listen anlegen.
- **Bearbeitung und Hilfsmittel**. Polylinien bearbeiten, Blöcke ersetzen, Objekte gemeinsam transformieren sowie Layer, Layouts und Zeichenreihenfolge verwalten.
- **Berechnung, Bauteile und Zeichnungen**. Längen und Flächen summieren, Bewehrung und Matten berechnen, Positionen und Stücklisten verwalten, Achsen, Höhen, Führungen und Ansichtsfenster einfügen und als PDF plotten.

## Aktualisieren oder deinstallieren

### Update-Center

![CadStudio 1.8.1 → 3.0.0](../images/de/updates.png)

1. CadStudio sucht einmal täglich auf GitHub nach Updates. Zeichnungsdaten werden dabei nicht übertragen. Sie können **Täglich prüfen** deaktivieren und jederzeit auf **Updates suchen** klicken.
2. Wählen Sie **Blätter und Schriftfelder**, **Lüftung**, **Raumflächen** oder **Sprachen**. Mit **Herunterladen** speichern Sie das gewählte Installationsprogramm für die Offline-Installation. Änderungen an gemeinsamen Komponenten erfordern das Gesamtpaket.
3. Speichern Sie Ihre Zeichnungen und schließen Sie AutoCAD, nanoCAD und die Palette. Klicken Sie auf **Installieren**, gewähren Sie unter Windows Administratorrechte und bestätigen Sie die Installation.

CadStudio prüft die RSA-Signatur des Manifests und die SHA-256-Prüfsumme jedes Pakets. Die EXE-Dateien haben keine Authenticode-Signatur.

### Ältere Versionen, Einstellungen und Deinstallation

Beim Update von `1.1.2` kann das Setup anbieten, den bisherigen Ordner als Sicherung zu verschieben. Bestätigen Sie den Vorgang, um fortzufahren. Bei zwei Kopien verschieben Sie die überzählige aus `ApplicationPlugins`.

Die Einstellungen und Entwürfe sind getrennt. AutoCAD verwendet `%LOCALAPPDATA%\SheetStudio` und den lokalen Port 8766, nanoCAD `%LOCALAPPDATA%\SheetStudio\nanoCAD` und Port 8767. Ist ein Port belegt, speichern Sie Ihre Arbeit in der anderen Instanz und schließen Sie diese.

Wenn Sie die AutoCAD-Multifunktionsleiste manuell geladen haben, entfernen Sie sie mit `CUIUNLOAD`. Speichern Sie Ihre Zeichnungen und schließen Sie AutoCAD, nanoCAD und die Palette. Beenden Sie CadStudio über das Symbol im Infobereich und deinstallieren Sie es in den Windows-Einstellungen.

## Hilfe

[Fehler melden](https://github.com/bit-mp3/CadStudio/issues/new)

Geben Sie AutoCAD- oder nanoCAD-Version, Update-Nummer und den Schritt an, bei dem der Fehler auftritt. Entfernen Sie persönliche Daten und Projektzeichnungen aus den Beispielen.
