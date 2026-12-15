<div align="center" dir="ltr">

[Русский](../../README.md) · **English** · [Deutsch](./de.md) · [Español](./es.md) · [Français](./fr.md) · [Português](./pt.md) · [简体中文](./zh.md) · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

Sheet layout and ventilation tools for AutoCAD on Windows x64

### [Download CadStudio for Windows](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[Command reference](./commands-en.md) · [Releases](https://github.com/bit-mp3/CadStudio/releases)

</div>

![Title block editor with a selected cell and signatory list](../images/en/stamp.png)

Need to change the reviewer’s name on twenty sheets? Open **Title blocks**, expand **Sheets** and select the sheets. Edit the name in the preview and click **Apply to sheets**. **Check the rest of the row before confirming.** Blank fields clear existing values. [Select fields for a batch update (Russian)](../commands.md#как-обновить-несколько-штампов)

## Interface language

CadStudio 1.6 lets you choose from 11 languages on first launch. To switch later, use the language selector next to the palette search box. Restart AutoCAD to refresh the native palette title.

Use the globe button to change languages while you work. The setting is saved locally for your Windows account and works offline. Search by translated name, Russian name or AutoCAD command code. Changing the language leaves title block contents, layer names and block names in your DWG untouched.

The installer offers Russian, English, German, Spanish, French, Brazilian Portuguese and Arabic. The AutoCAD ribbon (CUIX) and AutoLISP prompts remain in Russian. Some messages may appear in English or Russian.

## Drawing standard and language

In **Sheet borders** or **Title blocks**, set **Drawing standard** and **Drawing language** separately. For example, choose ANSI A-E for a US sheet with French labels. The preview and DWG use the selected language for built-in labels such as “Designed by” and “Checked by”. Names and project text stay as entered.

For a new blank draft, the default layout follows the interface language. Russian selects SPDS, Chinese selects a layout based on GB/T, and other languages select the international ISO layout. Brazil and the US have separate paper settings. Several countries share the ISO layout. Check the template against your project requirements. [Standards and sources (Russian)](../drawing-standards.md)

In AutoCAD 2021 and later, translated headings in built-in AutoLISP tables require Unicode mode (`LISPSYS` set to `1` or `2`).

## Compatibility

One installer covers the full edition of AutoCAD on Windows 10 and 11 x64. First check that your AutoCAD release runs on your version of Windows.

| AutoCAD | How to open CadStudio |
| --- | --- |
| 2015-2027 | Setup installs a separate library for each release. Open a DWG and choose the **Чертежи** ribbon tab. |
| 2012-2014 | AutoLISP opens the editor above the drawing. If the tab is missing, load `Start.lsp` manually. |
| 2010-2011 | Load `Start.lsp` manually to enable the palette and ribbon. |
| 2007-2009 | Manual loading enables the palette and commands. These releases have no **Чертежи** tab. |

In AutoCAD 2027 we tested the connection and ran commands in Core Console. For 2007-2026 we checked file selection and components without launching AutoCAD. A complete installation and window test inside AutoCAD is still pending. [Test results by release (Russian)](../build.md#проверки)

AutoCAD 2007-2024 requires .NET Framework 4.8. For Russian text in AutoCAD 2007-2020, the Windows system code page must be Windows-1251.

AutoCAD LT, macOS, web browsers, 32-bit Windows and AutoCAD releases before 2007 are unsupported. [Autodesk API comparison](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## Install CadStudio

1. Save your drawings, close AutoCAD and download [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe). The installer is unsigned. Compare its [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt) checksum with the published value before running it.
2. Run the EXE and choose Install. You need administrator rights and [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). Python is included. CadStudio requires no account or subscription.
3. Start one instance of AutoCAD and open a copy of a DWG. If the palette is hidden, enter `CADSTUDIOPALETTE`.

### Load the plug-in manually

Enter `APPLOAD`, paste this path in the file dialog and click Load.

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

You can also open the folder from the CadStudio entry in the Windows Start menu. The loader covers 2007-2020. If a command is unknown in another DWG, load the file again for that drawing. Leave global security settings unchanged.

## Create your first sheet

<img src="../images/en/palette.png" align="right" width="270" alt="Command search in the palette">

Under **Layout**, open **Sheet borders**. Choose a paper size and orientation. For a border only, leave **Include title block with border** unchecked.

Select it to enter the project name, stage and sheet number. On the next sheet, enable data transfer and automatic numbering so you only need to edit the sheet title.

In **Title blocks**, click a cell in the preview. Change roles, reorder rows and save sets of signatories for reuse.

Search by part of a name such as **Numbering**. If AutoCAD is waiting for a point or an object selection, finish the operation or click **Cancel command**.

<br clear="right">

[Sheet setup (Russian)](../commands.md#лист-с-рамкой) · [Title block editor (Russian)](../commands.md#редактор-штампа)

| Sheet borders | Sheet index |
| --- | --- |
| ![Paper size, orientation and margins](../images/en/frame.png) | ![Review sheet names and numbers](../images/en/book.png) |

## Ventilation and room areas

Check a known dimension first. One model unit must equal one millimetre. In **Room area** select the room outline, wall axes or both contours. Compare the clear area with the area measured to the wall centre lines, then place the label on the plan.

Open the area tool directly from **Apartment air exchange**. Complete the apartment data, save the schedule as CSV and send the airflow to **Duct sizing**.

Draw an open polyline or line segments along the duct centre line. Select the geometry, open **Route along axis** and click **Read axes**. Verify the cross-section, set up any outlets and click **Draw**.

### Use different grilles on one duct run

Choose **Detailed**, open **Outlets** and click a numbered point in the preview. For each outlet, choose one of five symbols or a block from the current DWG. Adjust its rotation and scale. The numbers appear only in the preview.

| Units | Outlets |
| --- | --- |
| ![Five ventilation symbols](../images/en/nodes.png) | ![A drawing block assigned to outlet three](../images/en/outlets.png) |

For a block stored in a separate file, open **Units** and select **DWG file**. [Example with three different blocks (Russian)](../../sheet-studio/Вентиляция.md#как-поставить-разные-блоки-на-одной-трассе)

### Check a route

Open **Route check**. For CadStudio ducts choose **Existing ductwork** and click **Check**. For pipes, select the centre lines in model space and choose **Selected axes**. Keep supply and return lines on separate layers.

The list shows gaps, overlaps and joints at different elevations. Specify a wall layer to check crossings in plan. Select a row and click **Show in plan** to zoom in. **Previous view** restores the previous view.

![A 12 mm gap selected in the results](../images/en/check.png)

The check leaves the geometry untouched. Verify elevations and openings at wall crossings yourself and run the check again after edits. [Check limits (Russian)](../../sheet-studio/Вентиляция.md#проверка-трасс)

### Measurements and sizing

| Room area | Apartment air exchange | Route along axis |
| --- | --- | --- |
| ![Two measurement boundaries in one room](../images/en/area.png) | ![Apartment airflow schedule](../images/en/air.png) | ![Duct route parameters](../images/en/route.png) |

Airflow and target velocity give a preliminary cross-section. Check pressure loss, noise and project requirements separately. Automatic axonometric views of ventilation systems are disabled.

[Create a duct from a polyline (Russian)](../commands.md#от-полилинии-до-воздуховода) · [Ventilation guide (Russian)](../../sheet-studio/Вентиляция.md)

## Tools at a glance

The ribbon contains 73 entries including the palette button. Palette search also finds seven ventilation and measurement tools. [Command reference](./commands-en.md)

- **Annotation and layout**. Copy with numbering, add dimensions, align text and create borders, title blocks, tables and schedules.
- **Editing and utilities**. Edit polylines, replace blocks, transform selections and manage layers, layouts and draw order.
- **Calculations, products and drawings**. Total lengths and areas, calculate reinforcement and mesh, manage item references and specifications, add axes, levels, leaders and viewports, and plot to PDF.

[Personal catalog (Russian)](../../sheet-studio/catalog/README.md)

## Update or uninstall

### Update center

Version 1.8.1 fits tool windows to the available space and adds a dimensioned duct section. New labels use fonts installed in Windows based on the drawing profile and script. Fonts are not bundled.

**CadStudio 1.8.1** requires the full installer. In 1.7.0, open the Update center from the Windows system tray. For earlier versions, download the full installer from the link above. The tray icon appears when the editor starts in AutoCAD and stays after you close AutoCAD. You can also use **Start > CadStudio > CadStudio Update center**.

1. CadStudio checks GitHub once a day without sending drawing data. Turn off **Check daily** to disable automatic checks, or click **Check for updates** at any time.
2. Select **Sheets and title blocks**, **Ventilation**, **Room areas** or **Languages**. Click **Download** to save that installer for offline use. Changes to shared components require the full installer.
3. Save your drawings and close AutoCAD. Click **Install**, approve the Windows administrator prompt and confirm the installation.

CadStudio verifies the manifest’s RSA signature and each package’s SHA-256 checksum. The EXE files have no Authenticode signature.

### Previous versions, settings and removal

When upgrading from `1.1.2` the installer may ask to move the old folder to a backup. Confirm to proceed. If it finds two copies, move the extra one outside `ApplicationPlugins`.

Settings and drafts are stored in `%LOCALAPPDATA%\SheetStudio`. The editor uses local port 8766. If another instance is using it, save your work there and close that instance.

Close AutoCAD and remove CadStudio from Windows installed apps. If you loaded the ribbon manually, unload it with `CUIUNLOAD`.

## Support

[Build from source (Russian)](../build.md) · [Report an issue](https://github.com/bit-mp3/CadStudio/issues/new)

Include your AutoCAD release and update number and the step where the problem appeared. Remove personal data and production drawings from examples.
