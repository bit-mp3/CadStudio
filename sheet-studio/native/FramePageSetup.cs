using System;
using System.Globalization;
using System.IO;
using System.Text.RegularExpressions;
using Autodesk.AutoCAD.DatabaseServices;

namespace CadStudio;

internal static class FramePageSetup
{
    private static readonly Regex MediaSize = new(
        @"\(([\d.]+)_x_([\d.]+)_(MM|IN|INCH|INCHES)\)", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    // Canonical DWG To PDF sizes can use millimetres or inches, irrespective of the drawing units.
    internal static bool? MatchMedia(string media, double width, double height)
    {
        if (media.IndexOf("full_bleed", StringComparison.OrdinalIgnoreCase) < 0)
            return null;
        var match = MediaSize.Match(media);
        if (!match.Success
            || !double.TryParse(match.Groups[1].Value, NumberStyles.Float, CultureInfo.InvariantCulture, out double first)
            || !double.TryParse(match.Groups[2].Value, NumberStyles.Float, CultureInfo.InvariantCulture, out double second))
            return null;
        if (!match.Groups[3].Value.Equals("MM", StringComparison.OrdinalIgnoreCase))
        {
            first *= 25.4;
            second *= 25.4;
        }
        bool Fits(double a, double b) => Math.Abs(a - width) <= .0100001 && Math.Abs(b - height) <= .0100001;
        if (Fits(first, second))
            return false;
        if (Fits(second, first))
            return true;
        return null;
    }

    internal static (double Width, double Height) PaperSize(Layout layout)
    {
        return ReadPaperSize(layout)
            ?? throw new InvalidOperationException("В параметрах листа укажи бумагу с размерами от 26 до 5000 мм.");
    }

    internal static (double Width, double Height)? ReadPaperSize(Layout layout)
    {
        try
        {
            var size = layout.PlotPaperSize;
            var (width, height) = layout.PlotRotation is PlotRotation.Degrees090 or PlotRotation.Degrees270
                ? (size.Y, size.X)
                : (size.X, size.Y);
            return width is >= 25.99 and <= 5000 && height is >= 25.99 and <= 5000
                ? (Math.Round(width, 2), Math.Round(height, 2))
                : null;
        }
        catch (Autodesk.AutoCAD.Runtime.Exception)
        {
            return null;
        }
    }

    internal static bool NeedsPlotSetup(Layout layout)
    {
        try
        {
            string device = layout.PlotConfigurationName?.Trim() ?? "";
            if (IsNoDevice(device))
                return true;

            var hasAvailableDevices = false;
            foreach (string? available in PlotSettingsValidator.Current.GetPlotDeviceList())
            {
                if (available is null || IsNoDevice(available))
                    continue;
                hasAvailableDevices = true;
                if (device.Equals(available, StringComparison.OrdinalIgnoreCase)
                    || (device.EndsWith(".pc3", StringComparison.OrdinalIgnoreCase)
                        && Path.GetFileName(device).Equals(Path.GetFileName(available), StringComparison.OrdinalIgnoreCase)))
                    return false;
            }
            return hasAvailableDevices;
        }
        catch (Autodesk.AutoCAD.Runtime.Exception)
        {
            return false;
        }
    }

    private static bool IsNoDevice(string name) =>
        string.IsNullOrWhiteSpace(name)
        || name.Equals("none", StringComparison.OrdinalIgnoreCase)
        || name.Equals("нет", StringComparison.OrdinalIgnoreCase)
        || name.Equals("none_device", StringComparison.OrdinalIgnoreCase);

    internal static (double Left, double Bottom, double Right, double Top) Margins(Layout layout, bool rotateMargins)
    {
        try
        {
            var margins = layout.PlotPaperMargins;
            var (left, bottom, right, top) = (
                margins.MinPoint.X, margins.MinPoint.Y, margins.MaxPoint.X, margins.MaxPoint.Y);
            if (!rotateMargins)
            {
                // Preserve the legacy printable-area placement in old manual and ISO drafts.
                return layout.PlotRotation is PlotRotation.Degrees090 or PlotRotation.Degrees270
                    ? (bottom, left, top, right)
                    : (left, bottom, right, top);
            }
            return layout.PlotRotation switch
            {
                PlotRotation.Degrees090 => (bottom, right, top, left),
                PlotRotation.Degrees180 => (right, top, left, bottom),
                PlotRotation.Degrees270 => (top, left, bottom, right),
                _ => (left, bottom, right, top),
            };
        }
        catch (Autodesk.AutoCAD.Runtime.Exception error)
        {
            if (!rotateMargins)
                return (0, 0, 0, 0);
            throw new InvalidOperationException(
                "Не удалось определить поля печати листа. Проверь устройство печати в параметрах листа.", error);
        }
    }

    internal static void Configure(Layout layout, double width, double height)
    {
        var validator = PlotSettingsValidator.Current;
        validator.SetPlotConfigurationName(layout, "DWG To PDF.pc3", null);
        validator.RefreshLists(layout);
        string? selected = null;
        bool rotate = true;
        foreach (string? media in validator.GetCanonicalMediaNameList(layout))
        {
            if (media is null || MatchMedia(media, width, height) is not bool needsRotation)
                continue;
            if (selected is not null && ((needsRotation && !rotate)
                || (needsRotation == rotate && string.CompareOrdinal(media, selected) >= 0)))
                continue;
            selected = media;
            rotate = needsRotation;
        }
        if (selected is null)
            throw new InvalidOperationException(
                "В DWG To PDF нет бумаги такого размера. Можно вставить рамку по настройкам на лист большего размера.");
        validator.SetCanonicalMediaName(layout, selected);
        validator.SetPlotPaperUnits(layout, PlotPaperUnit.Millimeters);
        validator.SetPlotRotation(layout, rotate ? PlotRotation.Degrees090 : PlotRotation.Degrees000);
        validator.SetPlotType(layout, PlotType.Window);
        validator.SetPlotWindowArea(layout, new Extents2d(0, 0, width, height));
        validator.SetPlotCentered(layout, true);
        validator.SetUseStandardScale(layout, false);
        validator.SetCustomPrintScale(layout, new CustomScale(1, 1));
        layout.PrintLineweights = true;
    }
}
