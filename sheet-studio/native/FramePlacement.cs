using System;
using System.Globalization;
using System.IO;
#if !NETFRAMEWORK
using System.Text.Json;
#endif
using System.Text.RegularExpressions;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Geometry;
using AcadApp = Autodesk.AutoCAD.ApplicationServices.Core.Application;

namespace CadStudio;

// Only these built-in words may reach the DWG as a localized format label.
// The sheet language and the selected drawing convention are independent.
internal sealed record FrameProfile(string Suffix, string Sheet, string Label,
    double Left, double Right, double Top, int Weight, FrameFont Font)
{
    private static readonly Regex CaptionPattern = new(
        @"\A(?:[AB][0-9]{1,2}(?:×[2-9])?|ANSI [A-E]|[0-9]+(?:\.[0-9]+)? × [0-9]+(?:\.[0-9]+)?)\z",
        RegexOptions.CultureInvariant);

    internal static FrameProfile Resolve(string profile, string language, bool gost, string caption,
        double width, double height)
    {
        if (profile is not ("ru" or "iso" or "br" or "cn" or "us")
            || caption.Length > 40 || !CaptionPattern.IsMatch(caption))
            throw new InvalidOperationException("Проверь формат и поля рамки.");
        var (format, sheet) = language switch
        {
            "ru" => ("Формат", "Лист"),
            "en" => ("Format", "Sheet"),
            "de" => ("Format", "Blatt"),
            "es" => ("Formato", "Hoja"),
            "fr" => ("Format", "Feuille"),
            "pt" => ("Formato", "Folha"),
            "zh" => ("幅面", "页码"),
            "hi" => ("आकार", "शीट"),
            "ar" => ("المقاس", "الورقة"),
            "bn" => ("মাপ", "শিট"),
            "ur" => ("سائز", "شیٹ"),
            _ => throw new InvalidOperationException("Проверь язык чертежа.")
        };
        string suffix = profile == "ru" && language == "ru"
            ? "" : "_P" + profile.ToUpperInvariant() + "_L" + language.ToUpperInvariant();
        if (gost)
        {
            bool tabular = Math.Abs(width - 297) <= .05 && Math.Abs(height - 210) <= .05;
            string label = format + " " + (language == "ru" && caption.StartsWith("A", StringComparison.Ordinal)
                && !caption.StartsWith("ANSI ", StringComparison.Ordinal) ? "А" + caption.Substring(1) : caption);
            return new FrameProfile(suffix, sheet, label, tabular ? 5 : 20, 5, tabular ? 20 : 5, 50,
                FrameFont.ForLabel(profile, language, label));
        }
        double shorter = Math.Min(width, height);
        var (left, edge, weight) = profile switch
        {
            "iso" => (20d, 10d, 70),
            "br" => (20d, 10d, shorter >= 594 - .05 ? 100 : 70),
            "cn" => (25d, shorter >= 420 - .05 ? 10d : 5d, 70),
            "us" => (12.7d, 12.7d, 70),
            _ => (20d, 5d, 35)
        };
        return new FrameProfile(suffix, sheet, caption, left, edge, edge, weight,
            FrameFont.ForLabel(profile, language, caption));
    }

    internal string DefinitionKey(string caption, bool numbered) =>
        Regex.Replace(caption, "[^A-Z0-9]+", "_") + Suffix + (numbered ? "_VOLUME" : "");
}

// Only choose fonts for CadStudio's own frame text. User styles are never changed.
internal sealed record FrameFont(string Name, string Family, string FileName, int CharacterSet)
{
    private static readonly FrameFont Gost = new("CS_GOST_2304_A", "GOST 2.304 type A", "GOST2304A.ttf", 204);
    private static readonly FrameFont Iso = new("CS_ISO_ISOCPEUR", "ISOCPEUR", "isocpeur.ttf", 0);
    private static readonly FrameFont Roman = new("CS_US_ROMANS", "RomanS", "romans__.ttf", 0);
    private static readonly FrameFont FangSong = new("CS_CN_FANGSONG", "FangSong", "simfang.ttf", 134);
    private static readonly FrameFont SimHei = new("CS_CN_SIMHEI", "SimHei", "simhei.ttf", 134);
    private static readonly FrameFont Nirmala = new("CS_NIRMALA_UI", "Nirmala UI", "Nirmala.ttc", 1);
    private static readonly FrameFont NirmalaTtf = Nirmala with { FileName = "Nirmala.ttf" };
    private static readonly FrameFont Arial = new("CS_ARIAL", "Arial", "arial.ttf", 0);

    internal static FrameFont ForLabel(string profile, string language, string label)
    {
        if (language == "zh") return FangSong;
        if (language is "hi" or "bn") return Nirmala;
        if (language is "ar" or "ur") return Arial;
        if (profile == "ru" || Regex.IsMatch(label, @"[\u0400-\u04ff]")) return Gost;
        return profile switch
        {
            "cn" => FangSong,
            "iso" or "br" => Iso,
            "us" when !Regex.IsMatch(label, @"[^\x20-\x7e]") => Roman,
            _ => Arial
        };
    }

    private FrameFont? Fallback => this == FangSong ? SimHei
        : this == Nirmala ? NirmalaTtf
        : this == Gost || this == Iso || this == Roman ? Arial : null;

    internal (FrameFont Font, string Path)? Installed()
    {
        string system = Environment.GetFolderPath(Environment.SpecialFolder.Fonts);
        string user = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "Microsoft", "Windows", "Fonts");
        for (FrameFont? candidate = this; candidate is not null; candidate = candidate.Fallback)
        {
            string path = Path.Combine(system, candidate.FileName);
            if (!File.Exists(path))
                path = Path.Combine(user, candidate.FileName);
            if (!File.Exists(path))
                continue;
            try
            {
                // A TTF copied to Fonts but not registered renders as simplex.shx.
                using var family = new System.Drawing.FontFamily(candidate.Family);
                if (family.IsStyleAvailable(System.Drawing.FontStyle.Regular))
                    return (candidate, path);
            }
            catch (ArgumentException) { } // GDI+ could not find this family.
        }
        return null;
    }
}

internal static class FramePlacement
{
    internal sealed class CadBusyException()
        : InvalidOperationException("Заверши текущую команду AutoCAD и повтори.") { }

    private const string FramePrefix = "SHEET_STUDIO_FRAME_";
    private const string VolumeTag = "VOLUME_NUMBER";
    private const string ViewportLayer = "EPSHEET_VIEWPORTS";
    private static readonly Regex CombinedFrame = new(@"\AEPSHEET_3_A[0-4](?:_CSG_[0-9]+)?\z", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    private sealed class FramePrintSpaceException(string message, double minimumBottom = 0) : InvalidOperationException(message)
    {
        internal double MinimumBottom { get; } = minimumBottom;
    }

    private static bool LayoutExists(LayoutManager layouts, Database db, string name)
    {
#if ACAD_PRE2018
        // AutoCAD 2015-2017 do not yet expose LayoutManager.LayoutExists.
        using var transaction = db.TransactionManager.StartOpenCloseTransaction();
        var names = (DBDictionary)transaction.GetObject(db.LayoutDictionaryId, OpenMode.ForRead);
        return names.Contains(name);
#else
        return layouts.LayoutExists(name);
#endif
    }

    internal static object Place(JsonElement message)
    {
        string mode = message.GetProperty("mode").GetString() ?? "";
        string document = message.GetProperty("document").GetString() ?? "";
        string target = message.GetProperty("target").GetString() ?? "";
        string caption = message.GetProperty("caption").GetString() ?? "";
        string profile = message.TryGetProperty("drawingProfile", out var region) ? region.GetString() ?? "" : "ru";
        string language = message.TryGetProperty("drawingLanguage", out var locale) ? locale.GetString() ?? "" : "ru";
        bool gost = message.GetProperty("gost").GetBoolean();
        bool autoOrient = message.TryGetProperty("autoOrient", out var orientationOption) && orientationOption.GetBoolean();
        bool setupPdf = message.TryGetProperty("pageSetup", out var pageSetup);
        int bottomMargin = message.GetProperty("bottomMargin").GetInt32();
        double width = message.GetProperty("width").GetDouble();
        double height = message.GetProperty("height").GetDouble();
        bool keepVolume = !message.TryGetProperty("numbering", out var numberingOption);
        string numbering = keepVolume ? "none" : numberingOption.GetString() ?? "";
        int manualNumber = numbering == "manual" && message.TryGetProperty("volumeNumber", out var numberValue)
            && numberValue.TryGetInt32(out int number) ? number : 0;
        if (mode is not ("new" or "current" or "configured")
            || !ValidSize(width) || !ValidSize(height) || bottomMargin is not (5 or 10 or 15 or 20)
            || (gost && bottomMargin > 10))
            throw new InvalidOperationException("Проверь формат и поля рамки.");
        if (numbering is not ("none" or "auto" or "manual") || (numbering == "manual" && manualNumber is < 1 or > 9999))
            throw new InvalidOperationException("Укажи номер листа в томе от 1 до 9999.");
        if (setupPdf && (pageSetup.GetString() != "pdf" || mode == "new"))
            throw new InvalidOperationException("Настройка PDF доступна при вставке рамки на текущий лист.");

        var doc = AcadApp.DocumentManager.MdiActiveDocument;
        if (doc is null || doc.Window.Handle.ToInt64().ToString(CultureInfo.InvariantCulture) != document)
            throw new InvalidOperationException("Открыт другой чертёж. Обнови лист в приложении перед вставкой.");
        if (doc.IsReadOnly)
            throw new InvalidOperationException("Чертёж открыт только для чтения.");
        if (!doc.Editor.IsQuiescent)
            throw new CadBusyException();

        bool create = mode == "new";
        var db = doc.Database;
        using var documentLock = doc.LockDocument();
        var layouts = LayoutManager.Current;
        string previous = layouts.CurrentLayout;
        ObjectId previousId = layouts.GetLayoutId(previous);
        string? created = null;
        try
        {
            double paperWidth;
            double paperHeight;
            string volume;
            bool repaired;
            ObjectId layoutId;
            using (var transaction = db.TransactionManager.StartTransaction())
            {
                var active = (Layout)transaction.GetObject(previousId, OpenMode.ForRead);
                string activeTarget = active.ModelType ? "" : $"{document}:{active.Handle}";
                if (target != activeTarget || (!create && active.ModelType))
                    throw new InvalidOperationException("Текущий лист изменился. Обнови его в приложении перед вставкой.");
                var activeSize = active.ModelType ? null : FramePageSetup.ReadPaperSize(active);
                if (autoOrient && mode != "current" && activeSize is { } knownSize)
                {
                    if ((knownSize.Width > knownSize.Height) != (width > height))
                        (width, height) = (height, width);
                }

                var style = FrameProfile.Resolve(profile, language, gost, caption, width, height);
                if (create)
                {
                    string baseName = style.Sheet + " " + caption;
                    string name = baseName;
                    for (int index = 2; LayoutExists(layouts, db, name); index++)
                        name = $"{baseName} ({index})";
                    layoutId = layouts.CreateLayout(name);
                    created = name;
                }
                else
                {
                    if (mode == "current" && activeSize is null)
                        throw new InvalidOperationException("Размер бумаги не задан. Выбери формат и нажми «Вставить рамку».");
                    if (activeSize is { } paper)
                    {
                        if (mode == "current" && (width != paper.Width || height != paper.Height))
                            throw new InvalidOperationException("Параметры бумаги изменились. Обнови лист и повтори вставку.");
                        if (mode == "configured" && (width > paper.Width + .01 || height > paper.Height + .01))
                            throw new InvalidOperationException("Выбранная рамка больше бумаги текущего листа.");
                    }
                    layoutId = previousId;
                }

                var layout = (Layout)transaction.GetObject(layoutId, create ? OpenMode.ForWrite : OpenMode.ForRead);
                repaired = !create && (setupPdf || activeSize is null || FramePageSetup.NeedsPlotSetup(layout));
                volume = numbering switch
                {
                    "auto" => layout.TabOrder.ToString(CultureInfo.InvariantCulture),
                    "manual" => manualNumber.ToString(CultureInfo.InvariantCulture),
                    _ => ""
                };

                if (!create && !repaired && gost)
                {
                    try
                    {
                        using var trial = db.TransactionManager.StartTransaction();
                        volume = AddFrame(db, trial, layout, width, height, bottomMargin, caption, gost, volume, keepVolume, style);
                        trial.Commit();
                    }
                    catch (FramePrintSpaceException error) when (error.MinimumBottom <= bottomMargin)
                    {
                        // Failed placement is rolled back before changing the current plot setup.
                        repaired = true;
                    }
                }
                if (create)
                    FramePageSetup.Configure(layout, width, height);
                else if (repaired)
                {
                    var repairSize = activeSize ?? (Width: width, Height: height);
                    layout.UpgradeOpen();
                    FramePageSetup.Configure(layout, repairSize.Width, repairSize.Height);
                }
                if (create || repaired || !gost)
                    volume = AddFrame(db, transaction, layout, width, height, bottomMargin, caption, gost, volume, keepVolume, style);
                (paperWidth, paperHeight) = FramePageSetup.PaperSize(layout);
                transaction.Commit();
            }

            if (created is not null)
            {
                layouts.CurrentLayout = created;
                UseNonPlotLayerForGeneratedViewports(db, layoutId);
            }
            else
            {
                // Plot settings can be committed while the editor still shows
                // the paper origin cached for the former plotter.
                try { doc.Editor.Regen(); }
                catch (Autodesk.AutoCAD.Runtime.Exception error) { SheetPanel.LogFailure(error); }
            }
            return new
            {
                drawing = Path.GetFileName(doc.Name),
                layout = created ?? previous,
                model = false,
                target = $"{document}:{layoutId.Handle}",
                document,
                width = paperWidth,
                height = paperHeight,
                orientation = paperWidth > paperHeight ? "landscape" : "portrait",
                paperNeedsSetup = false,
                frameFormat = caption,
                frameSize = mode == "configured" ? new[] { width, height } : null,
                volume,
                message = repaired ? "Рамка готова, лист настроен на PDF без полей" : "Рамка готова"
            };
        }
        catch
        {
            if (created is not null && LayoutExists(layouts, db, created))
            {
                try
                {
                    if (layouts.CurrentLayout == created)
                        layouts.CurrentLayout = previous;
                    layouts.DeleteLayout(created);
                }
                catch (Autodesk.AutoCAD.Runtime.Exception error)
                {
                    SheetPanel.LogFailure(error);
                }
            }
            throw;
        }
    }

    private static void UseNonPlotLayerForGeneratedViewports(Database db, ObjectId layoutId)
    {
        using var transaction = db.TransactionManager.StartTransaction();
        var layout = (Layout)transaction.GetObject(layoutId, OpenMode.ForRead);
        var viewports = layout.GetViewports();
        // AutoCAD creates the default viewports on activation. The first is the paper space viewport.
        if (viewports.Count <= 1)
            return;

        var layerId = FindOrCreateViewportLayer(db, transaction);
        for (int index = 1; index < viewports.Count; index++)
        {
            var viewport = (Viewport)transaction.GetObject(viewports[index], OpenMode.ForWrite);
            viewport.LayerId = layerId;
        }
        transaction.Commit();
    }

    private static ObjectId FindOrCreateViewportLayer(Database db, Transaction transaction)
    {
        var layers = (LayerTable)transaction.GetObject(db.LayerTableId, OpenMode.ForRead);
        for (int index = 1; ; index++)
        {
            string name = index == 1 ? ViewportLayer : $"{ViewportLayer}_{index}";
            if (layers.Has(name))
            {
                var existing = (LayerTableRecord)transaction.GetObject(layers[name], OpenMode.ForRead);
                if (!existing.IsPlottable && !existing.IsLocked && !existing.IsFrozen && !existing.IsOff)
                    return existing.ObjectId;
                continue;
            }

            layers.UpgradeOpen();
            var layer = new LayerTableRecord { Name = name, IsPlottable = false };
            var id = layers.Add(layer);
            transaction.AddNewlyCreatedDBObject(layer, true);
            return id;
        }
    }

    private static bool ValidSize(double size) => size >= 25.99 && size <= 5000;

    private static (ObjectId Id, string Suffix) FrameTextStyle(Database db, Transaction transaction,
        FrameFont requested)
    {
        var installed = requested.Installed();
        if (!installed.HasValue)
            return (db.Textstyle, "");
        var (spec, path) = installed.Value;

        var styles = (TextStyleTable)transaction.GetObject(db.TextStyleTableId, OpenMode.ForRead);
        for (int i = 0; ; i++)
        {
            string name = spec.Name + (i == 0 ? "" : "_" + i.ToString(CultureInfo.InvariantCulture));
            if (!styles.Has(name))
            {
                if (!styles.IsWriteEnabled)
                    styles.UpgradeOpen();
                var created = new TextStyleTableRecord
                {
                    Name = name,
                    FileName = spec.FileName,
                    Font = new Autodesk.AutoCAD.GraphicsInterface.FontDescriptor(
                        spec.Family, false, false, spec.CharacterSet, 34),
                    TextSize = 0,
                    XScale = 1,
                    ObliquingAngle = 0
                };
                ObjectId id = styles.Add(created);
                transaction.AddNewlyCreatedDBObject(created, true);
                return (id, "_" + name);
            }

            var style = (TextStyleTableRecord)transaction.GetObject(styles[name], OpenMode.ForRead);
            if (style.IsShapeFile || style.IsVertical || style.FlagBits != 0
                || style.TextSize != 0 || Math.Abs(style.XScale - 1) > 1e-8
                || Math.Abs(style.ObliquingAngle) > 1e-8 || !string.IsNullOrEmpty(style.BigFontFileName))
                continue;
            // After SAVEAS AutoCAD can retain the TTF family and clear the file name.
            // If both are present, neither is allowed to contradict the other.
            string file = style.FileName;
            bool hasFile = !string.IsNullOrEmpty(file);
            if (hasFile && !string.Equals(file, spec.FileName, StringComparison.OrdinalIgnoreCase)
                && !string.Equals(file, path, StringComparison.OrdinalIgnoreCase))
                continue;
            var font = style.Font;
            bool familyMatches = string.Equals(font.TypeFace, spec.Family, StringComparison.OrdinalIgnoreCase);
            if (!font.Bold && !font.Italic && (familyMatches || (hasFile && string.IsNullOrEmpty(font.TypeFace))))
                return (style.ObjectId, "_" + name);
        }
    }

    // Never edit a shared definition in place. Other layouts can still reference it.
    private static string DefinitionName(Transaction transaction, BlockTable blocks, string stem,
        string caption, ObjectId labelStyle, bool numbered, ObjectId numberStyle)
    {
        for (int i = 0; ; i++)
        {
            string name = stem + (i == 0 ? "" : "_D" + i.ToString(CultureInfo.InvariantCulture))
                + (numbered ? "_VOLUME" : "");
            if (!blocks.Has(name))
                return name;
            var block = (BlockTableRecord)transaction.GetObject(blocks[name], OpenMode.ForRead);
            bool label = false, number = false, valid = true;
            foreach (ObjectId id in block)
            {
                if (id.ObjectClass.Name == "AcDbText")
                {
                    var text = (DBText)transaction.GetObject(id, OpenMode.ForRead);
                    valid = !label && text.TextStyleId == labelStyle && text.TextString == caption;
                    label = true;
                }
                else if (id.ObjectClass.Name == "AcDbAttributeDefinition")
                {
                    var field = (AttributeDefinition)transaction.GetObject(id, OpenMode.ForRead);
                    valid = !number && field.TextStyleId == numberStyle
                        && field.Tag.Equals(VolumeTag, StringComparison.OrdinalIgnoreCase);
                    number = true;
                }
                if (!valid)
                    break;
            }
            if (valid && label && number == numbered)
                return name;
        }
    }

    private static string AddFrame(Database db, Transaction transaction, Layout layout,
        double width, double height, int bottomMargin, string caption, bool gost, string volume,
        bool keepVolume, FrameProfile style)
    {
        var paper = FramePageSetup.Margins(layout, gost || style.Weight is 70 or 100);
        if (gost && (paper.Left > style.Left + .01 || paper.Bottom > bottomMargin + .01
            || paper.Right > style.Right + .01 || paper.Top > style.Top + .01))
            throw new FramePrintSpaceException("Поля устройства печати больше полей рамки по ГОСТ. Выбери бумагу без полей или другое устройство печати.");
        double left = Math.Max(0, style.Left - paper.Left);
        double bottom = Math.Max(0, bottomMargin - paper.Bottom);
        double right = paper.Left + Math.Max(style.Right, paper.Right);
        double top = paper.Bottom + Math.Max(style.Top, paper.Top);
        if (left + right >= width || bottom + top >= height)
            throw new InvalidOperationException("Рамка с такими полями не помещается на бумаге.");
        var space = (BlockTableRecord)transaction.GetObject(layout.BlockTableRecordId, OpenMode.ForRead);
        BlockReference? previous = null;
        foreach (ObjectId id in space)
        {
            if (id.ObjectClass.Name != "AcDbBlockReference")
                continue;
            var reference = (BlockReference)transaction.GetObject(id, OpenMode.ForRead);
            if (CombinedFrame.IsMatch(reference.Name))
                throw new InvalidOperationException("На листе объединённая рамка eplisp. Чтобы вставить отдельную рамку, создай новый лист.");
            if (previous is null && reference.Name.StartsWith(FramePrefix, StringComparison.OrdinalIgnoreCase))
                previous = reference;
        }
        bool preserved = keepVolume && previous is not null && previous.Name.EndsWith("_VOLUME", StringComparison.OrdinalIgnoreCase);
        if (preserved)
        {
            foreach (ObjectId id in previous!.AttributeCollection)
            {
                var attr = (AttributeReference)transaction.GetObject(id, OpenMode.ForRead);
                if (!attr.Tag.Equals(VolumeTag, StringComparison.OrdinalIgnoreCase))
                    continue;
                volume = attr.TextString;
                break;
            }
        }
        bool numbered = preserved || volume.Length != 0;
        if (numbered && (width - right - left < 14 || height - top - bottom < (gost ? 6 : 12)))
            throw new InvalidOperationException("Поле номера не помещается в рамке. Выбери больший формат или отключи номер.");
        string dimensions = string.Join("_", Array.ConvertAll(new[] { width, height, left, bottom, right, top },
            value => Math.Round(value * 100).ToString(CultureInfo.InvariantCulture)));
        var blocks = (BlockTable)transaction.GetObject(db.BlockTableId, OpenMode.ForRead);
        string label = style.Label;
        var font = FrameTextStyle(db, transaction, style.Font);
        ObjectId labelStyle = font.Id;
        ObjectId numberStyle = font.Id;
        string stem = FramePrefix + dimensions + (gost ? "_SPDS1" : "") + "_FORMAT_"
            + style.DefinitionKey(caption, false) + font.Suffix;
        string name = DefinitionName(transaction, blocks, stem, label, labelStyle, numbered, numberStyle);
        if (previous is not null && previous.Name.Equals(name, StringComparison.OrdinalIgnoreCase))
        {
            var transform = previous.BlockTransform;
            if (!transform.IsEqualTo(Matrix3d.Identity))
            {
                previous.UpgradeOpen();
                previous.TransformBy(transform.Inverse());
            }
            if (numbered)
                WriteVolume(db, transaction, previous, volume, numberStyle);
            return volume;
        }

        ObjectId definition = blocks.Has(name) ? blocks[name]
            : CreateDefinition(db, transaction, blocks, name, left, bottom, width - right, height - top,
                style, gost, numbered, labelStyle, numberStyle);
        space.UpgradeOpen();
        var frame = new BlockReference(Point3d.Origin, definition);
        frame.SetDatabaseDefaults(db);
        space.AppendEntity(frame);
        transaction.AddNewlyCreatedDBObject(frame, true);
        if (numbered)
            WriteVolume(db, transaction, frame, volume, numberStyle);
        if (previous is not null)
        {
            previous.UpgradeOpen();
            previous.Erase();
        }
        return volume;
    }

    private static ObjectId CreateDefinition(Database db, Transaction transaction, BlockTable blocks, string name,
        double left, double bottom, double right, double top, FrameProfile style, bool gost, bool numbered,
        ObjectId labelStyle, ObjectId numberStyle)
    {
        blocks.UpgradeOpen();
        var definition = new BlockTableRecord { Name = name };
        ObjectId id = blocks.Add(definition);
        transaction.AddNewlyCreatedDBObject(definition, true);
        Point3d[] corners = [new(left, bottom, 0), new(right, bottom, 0), new(right, top, 0), new(left, top, 0)];
        for (int i = 0; i < corners.Length; i++)
            AppendLine(db, transaction, definition, corners[i], corners[(i + 1) % corners.Length], style.Weight);
        if (numbered)
            AddVolumeDefinition(db, transaction, definition, right, top, style.Weight, numberStyle);
        AddCaption(db, transaction, definition, left, bottom, right, top, style.Label, gost, numbered, labelStyle);
        return id;
    }

    private static void AppendLine(Database db, Transaction transaction, BlockTableRecord definition,
        Point3d first, Point3d last, int weight)
    {
        var line = new Line(first, last);
        line.SetDatabaseDefaults(db);
        line.LineWeight = (LineWeight)weight;
        if (weight != 35)
            line.Linetype = "Continuous";
        definition.AppendEntity(line);
        transaction.AddNewlyCreatedDBObject(line, true);
    }

    private static void AddVolumeDefinition(Database db, Transaction transaction, BlockTableRecord definition,
        double right, double top, int weight, ObjectId numberStyle)
    {
        var corner = new Point3d(right - 14, top - 6, 0);
        AppendLine(db, transaction, definition, new Point3d(corner.X, top, 0), corner, weight);
        AppendLine(db, transaction, definition, corner, new Point3d(right, corner.Y, 0), weight);
        var point = new Point3d(right - 7, top - 3, 0);
        var field = new AttributeDefinition();
        field.SetDatabaseDefaults(db);
        field.TextStyleId = numberStyle;
        field.Tag = VolumeTag;
        field.Prompt = "Номер листа в томе";
        field.Height = 2.5;
        field.Position = point;
        field.HorizontalMode = TextHorizontalMode.TextCenter;
        field.VerticalMode = TextVerticalMode.TextVerticalMid;
        field.AlignmentPoint = point;
        definition.AppendEntity(field);
        transaction.AddNewlyCreatedDBObject(field, true);
    }

    private static void WriteVolume(Database db, Transaction transaction, BlockReference frame, string volume, ObjectId numberStyle)
    {
        foreach (ObjectId id in frame.AttributeCollection)
        {
            var attr = (AttributeReference)transaction.GetObject(id, OpenMode.ForRead);
            if (!attr.Tag.Equals(VolumeTag, StringComparison.OrdinalIgnoreCase))
                continue;
            if (attr.TextString != volume || attr.TextStyleId != numberStyle)
            {
                if (!attr.IsWriteEnabled)
                    attr.UpgradeOpen();
                attr.TextStyleId = numberStyle;
                attr.TextString = volume;
                attr.AdjustAlignment(db);
            }
            return;
        }

        var definition = (BlockTableRecord)transaction.GetObject(frame.BlockTableRecord, OpenMode.ForRead);
        foreach (ObjectId id in definition)
        {
            if (id.ObjectClass.Name != "AcDbAttributeDefinition")
                continue;
            var field = (AttributeDefinition)transaction.GetObject(id, OpenMode.ForRead);
            if (!field.Tag.Equals(VolumeTag, StringComparison.OrdinalIgnoreCase))
                continue;
            if (!frame.IsWriteEnabled)
                frame.UpgradeOpen();
            var attr = new AttributeReference();
            attr.SetAttributeFromBlock(field, frame.BlockTransform);
            attr.TextStyleId = numberStyle;
            attr.TextString = volume;
            frame.AttributeCollection.AppendAttribute(attr);
            transaction.AddNewlyCreatedDBObject(attr, true);
            attr.AdjustAlignment(db);
            return;
        }
        throw new InvalidOperationException("В блоке рамки отсутствует поле номера в томе.");
    }

    private static void AddCaption(Database db, Transaction transaction, BlockTableRecord definition,
        double left, double bottom, double right, double top, string caption, bool gost, bool numbered,
        ObjectId labelStyle)
    {
        double availableWidth = right - left;
        double availableHeight = top - bottom;
        double xInset = gost ? 1 : Math.Min(2, availableWidth / 10);
        double topInset = Math.Min(2, availableHeight / 10);
        double textHeight = gost ? 2.5
            : Math.Min(3, Math.Min((availableWidth - 2 * xInset) / caption.Length, availableHeight / 3));
        double y = gost ? bottom - textHeight - .5 : top - topInset - (numbered ? 6 : 0);
        if (gost && y < 0)
            throw new FramePrintSpaceException("Для обозначения формата мало места под рамкой. Выбери нижнее поле 10 мм или бумагу без полей.", textHeight + .5);

        var point = new Point3d(right - xInset, y, 0);
        var label = new DBText();
        label.SetDatabaseDefaults(db);
        label.TextStyleId = labelStyle;
        label.TextString = caption;
        label.Height = textHeight;
        label.Position = point;
        label.HorizontalMode = TextHorizontalMode.TextRight;
        label.VerticalMode = gost ? TextVerticalMode.TextBottom : TextVerticalMode.TextTop;
        label.AlignmentPoint = point;
        definition.AppendEntity(label);
        transaction.AddNewlyCreatedDBObject(label, true);
        label.AdjustAlignment(db);
        if (!gost)
            return;

        var ink = label.GeometricExtents;
        double inkHeight = ink.MaxPoint.Y - ink.MinPoint.Y;
        if (ink.MinPoint.X < left)
            throw new InvalidOperationException("Текст формата не помещается под рамкой. Выбери нижнее поле 10 мм или проверь текстовый стиль.");
        if (inkHeight + .5 > bottom)
            throw new FramePrintSpaceException("Текст формата не помещается под рамкой. Выбери нижнее поле 10 мм или проверь текстовый стиль.", inkHeight + .5);
        label.AlignmentPoint = new Point3d(point.X, y + (bottom - inkHeight) / 2 - ink.MinPoint.Y, 0);
        label.AdjustAlignment(db);
    }
}
