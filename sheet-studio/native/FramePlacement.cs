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
    double Left, double Right, double Top, int Weight)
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
            return new FrameProfile(suffix, sheet, label, tabular ? 5 : 20, 5, tabular ? 20 : 5, 50);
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
        return new FrameProfile(suffix, sheet, caption, left, edge, edge, weight);
    }

    internal string DefinitionKey(string caption, bool numbered) =>
        Regex.Replace(caption, "[^A-Z0-9]+", "_") + Suffix + (numbered ? "_VOLUME" : "");
}

internal static class FramePlacement
{
    internal sealed class CadBusyException()
        : InvalidOperationException("Заверши текущую команду AutoCAD и повтори.") { }

    private const string FramePrefix = "SHEET_STUDIO_FRAME_";
    private const string VolumeTag = "VOLUME_NUMBER";
    private const string ViewportLayer = "EPSHEET_VIEWPORTS";
    private static readonly Regex CombinedFrame = new(@"\AEPSHEET_3_A[0-4]\z", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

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
        string name = FramePrefix + dimensions + (gost ? "_SPDS1" : "") + "_FORMAT_"
            + style.DefinitionKey(caption, numbered);
        if (previous is not null && previous.Name.Equals(name, StringComparison.OrdinalIgnoreCase))
        {
            var transform = previous.BlockTransform;
            if (!transform.IsEqualTo(Matrix3d.Identity))
            {
                previous.UpgradeOpen();
                previous.TransformBy(transform.Inverse());
            }
            if (numbered)
                WriteVolume(db, transaction, previous, volume);
            return volume;
        }

        var blocks = (BlockTable)transaction.GetObject(db.BlockTableId, OpenMode.ForRead);
        ObjectId definition = blocks.Has(name) ? blocks[name]
            : CreateDefinition(db, transaction, blocks, name, left, bottom, width - right, height - top, style, gost, numbered);
        space.UpgradeOpen();
        var frame = new BlockReference(Point3d.Origin, definition);
        frame.SetDatabaseDefaults(db);
        space.AppendEntity(frame);
        transaction.AddNewlyCreatedDBObject(frame, true);
        if (numbered)
            WriteVolume(db, transaction, frame, volume);
        if (previous is not null)
        {
            previous.UpgradeOpen();
            previous.Erase();
        }
        return volume;
    }

    private static ObjectId CreateDefinition(Database db, Transaction transaction, BlockTable blocks, string name,
        double left, double bottom, double right, double top, FrameProfile style, bool gost, bool numbered)
    {
        blocks.UpgradeOpen();
        var definition = new BlockTableRecord { Name = name };
        ObjectId id = blocks.Add(definition);
        transaction.AddNewlyCreatedDBObject(definition, true);
        Point3d[] corners = [new(left, bottom, 0), new(right, bottom, 0), new(right, top, 0), new(left, top, 0)];
        for (int i = 0; i < corners.Length; i++)
            AppendLine(db, transaction, definition, corners[i], corners[(i + 1) % corners.Length], style.Weight);
        if (numbered)
            AddVolumeDefinition(db, transaction, definition, right, top, style.Weight);
        AddCaption(db, transaction, definition, left, bottom, right, top, style.Label, gost, numbered);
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
        double right, double top, int weight)
    {
        var corner = new Point3d(right - 14, top - 6, 0);
        AppendLine(db, transaction, definition, new Point3d(corner.X, top, 0), corner, weight);
        AppendLine(db, transaction, definition, corner, new Point3d(right, corner.Y, 0), weight);
        var point = new Point3d(right - 7, top - 3, 0);
        var field = new AttributeDefinition();
        field.SetDatabaseDefaults(db);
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

    private static void WriteVolume(Database db, Transaction transaction, BlockReference frame, string volume)
    {
        foreach (ObjectId id in frame.AttributeCollection)
        {
            var attr = (AttributeReference)transaction.GetObject(id, OpenMode.ForRead);
            if (!attr.Tag.Equals(VolumeTag, StringComparison.OrdinalIgnoreCase))
                continue;
            if (attr.TextString != volume)
            {
                attr.UpgradeOpen();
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
            if (field.Tag != VolumeTag)
                continue;
            if (!frame.IsWriteEnabled)
                frame.UpgradeOpen();
            var attr = new AttributeReference();
            attr.SetAttributeFromBlock(field, frame.BlockTransform);
            attr.TextString = volume;
            frame.AttributeCollection.AppendAttribute(attr);
            transaction.AddNewlyCreatedDBObject(attr, true);
            attr.AdjustAlignment(db);
            return;
        }
        throw new InvalidOperationException("В блоке рамки отсутствует поле номера в томе.");
    }

    private static void AddCaption(Database db, Transaction transaction, BlockTableRecord definition,
        double left, double bottom, double right, double top, string caption, bool gost, bool numbered)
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
