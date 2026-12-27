<div align="center" dir="ltr">

[Русский](../../README.md) · **English** · [Deutsch](./de.md) · [Español](./es.md) · [Français](./fr.md) · [Português](./pt.md) · [简体中文](./zh.md) · [हिन्दी](./hi.md) · [العربية](./ar.md) · [বাংলা](./bn.md) · [اردو](./ur.md)

# CadStudio

Sheet preparation and building services for AutoCAD and nanoCAD 25 on Windows x64

### [Download CadStudio for Windows](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe)

[Command reference](./commands-en.md) · [Releases](https://github.com/bit-mp3/CadStudio/releases) · [Illustrated guide · PDF](https://github.com/bit-mp3/CadStudio/releases/download/v3.0.0/CadStudio-3.0.0-Guide-EN.pdf)

</div>

CadStudio 3.0 brings ventilation, water supply, drainage and heating into one model. Find clashes, pass room airflow to a heating calculation and export a combined bill of materials. nanoCAD 25 now has its own palette.

> The screenshots show the updated source with localized sample data. The original 3.0.0 installers still show some labels in Russian. Text you enter in a DWG keeps its original spelling.

![Engineering model · Clashes](../images/en/model.png)

**Project → Engineering model → Example**

Open Project, choose Engineering model and start the example. Switch between plan and axonometry. Hide one of the four systems to see what passes through each of the two rooms.

Select the third clash. The two runs have 13.98 mm of clearance against a target of 50 mm. The first two pairs overlap. For pipes, include wall thickness and insulation in the radius allowance.

## Interface language

Select the globe next to search to switch between 11 languages. Restart AutoCAD to refresh the native palette title.

The setting is saved locally for your Windows account and works offline. Search by translated name, Russian name or AutoCAD command code. Changing the language leaves title block contents, layer names and block names in your DWG untouched.

![Interface language](../images/en/languages.png)

The installer offers Russian, English, German, Spanish, French, Brazilian Portuguese and Arabic. The AutoCAD ribbon (CUIX) and AutoLISP prompts remain in Russian. Some messages may appear in English or Russian.

## Compatibility

One installer covers the full edition of AutoCAD on Windows 10 and 11 x64. First check that your AutoCAD release runs on your version of Windows.

| CAD | How to open CadStudio |
| --- | --- |
| AutoCAD 2015-2027 | Setup picks the library for your AutoCAD release. Open a drawing and enter `CADSTUDIOPALETTE`. |
| AutoCAD 2012-2014 | AutoLISP opens the editor above the drawing. If the tab is missing, load `Start.lsp` manually. |
| AutoCAD 2010-2011 | Load `Start.lsp` manually to enable the palette and ribbon. |
| AutoCAD 2007-2009 | Load `Start.lsp` manually to enable the palette and commands. These releases have no ribbon tab for CadStudio. |
| nanoCAD 25 x64 | Open a DWG in a single instance of nanoCAD 25 x64. Start **CadStudio nanoCAD** from the Windows Start menu. Select the objects, read them into the palette and check the selection again after changes. The palette requires .NET Framework 4.8. |

AutoCAD 2007-2024 requires .NET Framework 4.8. For Russian text in AutoCAD 2007-2020, the Windows system code page must be Windows-1251.

AutoCAD LT, macOS, web browsers, 32-bit Windows and AutoCAD releases before 2007 are unsupported. [Autodesk API comparison](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-LT-Customization/files/GUID-E6429154-36DF-4D84-8ABC-9FCA15B66158.htm)

## Install CadStudio

Upgrade directly from 1.8.1 using the full installer. The shared core changed. Save your work and close both CAD applications and the palette. For a manual installation, exit the CadStudio tray icon first. The four module installers require a compatible core.

1. Save your drawings, close AutoCAD and download [CadStudio-Setup-x64.exe](https://github.com/bit-mp3/CadStudio/releases/latest/download/CadStudio-Setup-x64.exe). The installer is unsigned. Compare its [SHA-256](https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt) checksum with the published value before running it.
2. Run the EXE and choose Install. You need administrator rights and [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/). Python is included. CadStudio requires no account or subscription.
3. Start one instance of AutoCAD and open a copy of a DWG. If the palette is hidden, enter `CADSTUDIOPALETTE`.

### Load the plug-in manually

Enter `APPLOAD`, paste this path in the file dialog and click Load.

```text
%ProgramFiles%\Autodesk\ApplicationPlugins\CadStudio.bundle\Contents\legacy\Start.lsp
```

You can also open the folder from the CadStudio entry in the Windows Start menu. The loader covers 2007-2020. If a command is unknown in another DWG, load the file again for that drawing. Leave global security settings unchanged.

### nanoCAD 25 x64

Settings and history are separate from AutoCAD. Transfer calculations with JSON and read the geometry again to bind them to another drawing. Prepare axes and blocks in the DWG. AutoLISP, the AutoCAD ribbon, routing by points and external DWG block libraries are unavailable here.

![nanoCAD 25 · Water supply](../images/en/nano-water.png)

## What changed since 1.8.1

### 3.0 · Engineering model

Check the terminal assignments. In Rooms, select the living room and use its supply airflow. Changing 45 to 120 m³/h raises the total load from 2,173.05 to 3,278.55 W and the section count from 18 to 27. Review outdoor air and heat recovery before saving.

![Use airflow](../images/en/model-review.png)

Each drawing keeps its last ten revisions. Restoring one creates a new revision. Insert the combined table in the DWG or export a seven-sheet Excel workbook. Save JSON for an independent copy.

The check covers straight runs and radiator bodies. Review walls, structures, fittings and radiator connections separately. Choose a room manually for a point on a boundary.

### 3.0 · CADBereit

Export an exact `.ap` model or a copy with plans and axonometric views. Review transition positions and invert levels before confirming. Import `report.json` as a new model or update flows only after checking geometry and sizes.

![CADBereit · AP](../images/en/model-cadbereit.png)

In S1 the transition on N3-N4 changes the diameter from 160 to 180 mm. Moving it 450 mm from the tee affects only the exported copy.

### 2.3 · Heat loss and radiators

Trace each room. Check wall dimensions, windows, temperatures and heat transfer coefficients. Compare transmission and ventilation losses, radiator output and section count.

Verify radiator clearances and the pressure drop in parallel branches. Place the radiators in the DWG and export the six-sheet Excel report.

| Heat loss and radiators | Walls and windows |
| --- | --- |
| ![Heat loss and radiators](../images/en/heating.png) | ![Walls and windows](../images/en/heat-wall.png) |

Before importing airflow, the living room needs 11 sections and the study needs 7. Compare these values with the 18 sections shown above the plan.

### 2.2 · Water supply

For V1, T3 and T4, verify the inlet, elevations, fixture counts, design flows, internal diameters and losses. Check the required flow and head before selecting a pump.

Compare the duty point with a pump curve. Paste data from Excel or load CSV or TSV. Confirm operating conditions and the actual manufacturer’s curve before ordering.

| Water supply | Pump curve |
| --- | --- |
| ![Water supply](../images/en/water.png) | ![Pump curve](../images/en/pump-curve.png) |

At 1.872 m³/h, the example requires 14.552 m of head. The curve shows 19.58 m at that flow. Check the 5.028 m difference.

### 2.2 · Drainage

For K1 and K2, check slopes, invert levels, filling ratios, velocities and drops. Review stacks separately. Place connection blocks and draw 3D invert lines for design slopes. Check the axonometric view before exporting.

| Drainage | Axonometry |
| --- | --- |
| ![Drainage](../images/en/drain.png) | ![Drainage · Axonometry](../images/en/drain-axon.png) |

Trace the shower connection from N9 (+3.194 m) down to N1 (+0.000 m). Follow the arrows towards the stack.

### 2.1 · Duct losses and quantities

Read the selected axes. Set the connection point and terminal flows, then choose round or rectangular ducts. Follow the critical path and compare velocity, friction losses, local losses and pressure differences.

![Axonometry](../images/en/axon.png)

Review the axonometric view, duct lengths, surface areas, elbows and tees. Export to Excel or insert the schedule in the drawing.

| Duct losses and quantities | Bill of materials |
| --- | --- |
| ![Duct losses and quantities](../images/en/network.png) | ![Bill of materials](../images/en/network-spec.png) |

Follow the critical path from N1 to N8. Select a segment to locate it on the diagram and check its individual pressure loss.

### 2.0 · Publish sheets

Run `CADSTUDIOISSUE` to check sheets across open drawings for gaps, duplicates and plot settings. Preview the linked sheet index before updating it. Sheet notes are preserved. `CSTSHEETBOOK` still opens AutoCAD’s native `PUBLISH` dialog.

![Publish sheets](../images/en/release.png)

Export title blocks from the active drawing to XLSX. Change two cells, reload the workbook and compare each row before applying it.

![Review changes · Excel](../images/en/excel-review.png)

Choose a bookmarked PDF or separate PDFs in a ZIP. After accepting the first issue, compare newly plotted pages to publish changed sheets only. Set a paper size and PDF plotter per sheet. The limit is 100 sheets and 96 MB per batch.

### 1.9 · Title blocks

Select several sheets and tick only the columns to change. To replace a surname, leave signatures and dates unchecked. Compare the old and new values before writing. Empty cells are skipped by default and clearing requires confirmation.

![Title blocks · Review changes](../images/en/compare-stamps.png)

Star a command to keep it handy across languages. Apartment airflow drafts are saved separately for each DWG. Reopen the drawing to continue, or move a draft with JSON. Resolve any conflict before replacing a newer edit.

![Apartment air exchange](../images/en/air-draft.png)

### 3.0.0 · Checks

The palette retries a busy AutoCAD connection without replaying edits. It checks both the active drawing and layout after a tab change. Reprinting embedded fonts causes fewer false changes. Closing a window preserves the last edit.

For 3.0.0, 599 automated tests passed. The upgrade retained settings and all 348 installed files matched the package. Test drawings in AutoCAD 2027 and nanoCAD 25 covered calculations, title blocks, schedules, Excel, printing, saving and reopening. Earlier AutoCAD versions were checked for package selection only.

> Use a copy of the DWG. Verify that one drawing unit equals one millimetre. Use tree networks without loops. The calculations are preliminary. Check inputs, equipment and results before issuing drawings.

## Drawing standard and language

In **Sheet borders** or **Title blocks**, set **Drawing standard** and **Drawing language** separately. For example, choose ANSI A-E for a US sheet with French labels. The preview and DWG use the selected language for built-in labels such as “Designed by” and “Checked by”. Names and project text stay as entered.

For a new blank draft, the default layout follows the interface language. Russian selects SPDS, Chinese selects a layout based on GB/T, and other languages select the international ISO layout. Brazil and the US have separate paper settings. Several countries share the ISO layout. Check the template against your project requirements.

In AutoCAD 2021 and later, translated headings in built-in AutoLISP tables require Unicode mode (`LISPSYS` set to `1` or `2`).

## Create your first sheet

<img src="../images/en/palette.png" align="right" width="270" alt="Command search in the palette">

Under **Layout**, open **Sheet borders**. Choose a paper size and orientation. For a border only, leave **Include title block with border** unchecked.

Select it to enter the project name, stage and sheet number. On the next sheet, enable data transfer and automatic numbering so you only need to edit the sheet title.

In **Title blocks**, click a cell in the preview. Change roles, reorder rows and save sets of signatories for reuse.

Search by part of a name such as **Numbering**. If AutoCAD is waiting for a point or an object selection, finish the operation or click **Cancel command**.

<br clear="right">

![Title block editor with a selected cell and signatory list](../images/en/stamp.png)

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

For a block stored in a separate file, open **Units** and select **DWG file**.

### Check a route

Open **Route check**. For CadStudio ducts choose **Existing ductwork** and click **Check**. For pipes, select the centre lines in model space and choose **Selected axes**. Keep supply and return lines on separate layers.

The list shows gaps, overlaps and joints at different elevations. Specify a wall layer to check crossings in plan. Select a row and click **Show in plan** to zoom in. **Previous view** restores the previous view.

![A 12 mm gap selected in the results](../images/en/check.png)

The check leaves the geometry untouched. Verify elevations and openings at wall crossings yourself and run the check again after edits.

### Measurements and sizing

| Room area | Apartment air exchange | Route along axis |
| --- | --- | --- |
| ![Two measurement boundaries in one room](../images/en/area.png) | ![Apartment airflow schedule](../images/en/air.png) | ![Duct route parameters](../images/en/route.png) |

Airflow and target velocity give a preliminary cross-section.

![Duct sizing](../images/en/section.png)

## Tools at a glance

[Command reference](./commands-en.md) · Search by translated label, Russian name or command code. The AutoCAD ribbon uses Russian names. Some commands request input on the command line.

- **Annotation and layout**. Copy with numbering, add dimensions, align text and create borders, title blocks, tables and schedules.
- **Editing and utilities**. Edit polylines, replace blocks, transform selections and manage layers, layouts and draw order.
- **Calculations, products and drawings**. Total lengths and areas, calculate reinforcement and mesh, manage item references and specifications, add axes, levels, leaders and viewports, and plot to PDF.

## Update or uninstall

### Update center

![CadStudio 1.8.1 → 3.0.0](../images/en/updates.png)

1. CadStudio checks GitHub once a day without sending drawing data. Turn off **Check daily** to disable automatic checks, or click **Check for updates** at any time.
2. Select **Sheets and title blocks**, **Ventilation**, **Room areas** or **Languages**. Click **Download** to save that installer for offline use. Changes to shared components require the full installer.
3. Save your drawings and close AutoCAD, nanoCAD and the palette. Click **Install**, approve the Windows administrator prompt and confirm the installation.

CadStudio verifies the manifest’s RSA signature and each package’s SHA-256 checksum. The EXE files have no Authenticode signature.

### Previous versions, settings and removal

When upgrading from `1.1.2` the installer may ask to move the old folder to a backup. Confirm to proceed. If it finds two copies, move the extra one outside `ApplicationPlugins`.

Settings and drafts are separate. AutoCAD uses `%LOCALAPPDATA%\SheetStudio` and local port 8766. nanoCAD uses `%LOCALAPPDATA%\SheetStudio\nanoCAD` and port 8767. If a port is busy, save your work in the other instance and close it.

If you loaded the AutoCAD ribbon manually, unload it with `CUIUNLOAD`. Save your drawings and close AutoCAD, nanoCAD and the palette. Exit CadStudio from the system tray, then uninstall it from Windows Settings.

## Support

[Report an issue](https://github.com/bit-mp3/CadStudio/issues/new)

Include your AutoCAD or nanoCAD release and update number and the step where the problem appeared. Remove personal data and production drawings from examples.
