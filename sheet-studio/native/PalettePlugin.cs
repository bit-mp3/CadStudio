using System;
using System.Drawing;
using System.Runtime.InteropServices;
using Autodesk.AutoCAD.DatabaseServices;
using Autodesk.AutoCAD.Runtime;
using Autodesk.AutoCAD.Windows;
using AcadApp = Autodesk.AutoCAD.ApplicationServices.Core.Application;
using Screen = System.Windows.Forms.Screen;

[assembly: ExtensionApplication(typeof(CadStudio.PalettePlugin))]
[assembly: CommandClass(typeof(CadStudio.PalettePlugin))]

namespace CadStudio;

public sealed class PalettePlugin : IExtensionApplication
{
    private static PaletteSet? _palette;
    private static SheetPanel? _panel;
    private static ToolDialog? _toolDialog;
    private static ToolDialog? _roomDialog;

    public void Initialize() => AcadApp.Idle += ShowAtStartup;

    public void Terminate()
    {
        AcadApp.Idle -= ShowAtStartup;
        _roomDialog?.CloseDirectly();
        _toolDialog?.CloseDirectly();
        _panel?.Dispose();
    }

    [CommandMethod("CADSTUDIOPALETTE", CommandFlags.Session)]
    public static void ShowPalette() => TryShow("");

    [CommandMethod("CADSTUDIOFRAMES", CommandFlags.Session)]
    public static void ShowFrames() => TryShow("frames");

    [CommandMethod("CADSTUDIOSTAMP", CommandFlags.Session)]
    public static void ShowStamps() => TryShow("stamp");

    [CommandMethod("CADSTUDIOBOOK", CommandFlags.Session)]
    public static void ShowBook() => TryShow("book");

    [LispFunction("CadStudioShowTool")]
    public static ResultBuffer? ShowTool(ResultBuffer? args)
    {
        string destination = "";
        if (args is not null)
        {
            foreach (TypedValue value in args)
            {
                if (value.Value is string text)
                {
                    destination = text;
                    break;
                }
            }
        }

        return TryShow(destination) ? new ResultBuffer(new TypedValue((int)LispDataType.Text, "OK")) : null;
    }

    private static void ShowAtStartup(object? sender, EventArgs e)
    {
        if (AcadApp.MainWindow.Handle == IntPtr.Zero)
            return;

        AcadApp.Idle -= ShowAtStartup;
        TryShow("");
    }

    private static bool TryShow(string destination)
    {
        try
        {
            if (destination.Length != 0)
                return ShowToolDialog(destination);

            bool firstShow = _palette is null;
            if (firstShow)
                CreatePalette();

            _palette!.Visible = true;
            if (firstShow)
                FloatPalette(_palette);
            _panel!.Open("");
            return true;
        }
        catch (System.Exception error)
        {
            SheetPanel.LogFailure(error);
            return false;
        }
    }

    internal static void ShowRoomArea() => TryShow("room");

    private static bool ShowToolDialog(string name)
    {
        if (ToolDialog.Presentation(name) is not ToolPresentation tool)
            return false;

        // Measuring a room should leave an unfinished air balance open.
        if (name == "room")
        {
            if (_roomDialog is null)
            {
                _roomDialog = ToolDialog.ShowOwned(AcadApp.MainWindow.Handle, tool);
                _roomDialog.Closed += (_, _) => _roomDialog = null;
            }
            _roomDialog.Open(name, tool);
            return true;
        }

        if (_toolDialog is null)
        {
            // Modeless so selecting objects or a layout in AutoCAD still works.
            _toolDialog = ToolDialog.ShowOwned(AcadApp.MainWindow.Handle, tool);
            _toolDialog.Closed += (_, _) => _toolDialog = null;
        }

        _toolDialog.Open(name, tool);
        return true;
    }

    private static void CreatePalette()
    {
        var palette = new PaletteSet("Листы и штампы", new Guid("6DD8FAFC-78E7-4F60-99B9-CB711EB3EBA7"))
        {
            Style = PaletteSetStyles.ShowCloseButton | PaletteSetStyles.ShowPropertiesMenu,
            KeepFocus = false,
            DockEnabled = DockSides.None
        };
        var panel = new SheetPanel(openTool: name => TryShow(name));
        try
        {
            palette.AddVisual("Чертежи", panel, true);
        }
        catch
        {
            panel.Dispose();
            palette.Dispose();
            throw;
        }

        _palette = palette;
        _panel = panel;
    }

    private static void FloatPalette(PaletteSet palette)
    {
        // AutoCAD creates the floating frame when the palette becomes visible.
        var window = AcadApp.MainWindow;
        var screen = Screen.FromHandle(window.Handle).WorkingArea;
        Rectangle bounds = GetWindowRect(window.Handle, out var rect)
            ? Rectangle.FromLTRB(rect.Left, rect.Top, rect.Right, rect.Bottom)
            : screen;
        const int width = 304;
        int height = Math.Clamp(bounds.Height - 145, 290, 360);
        int left = Math.Clamp(bounds.Right - width - 18,
            screen.Left, Math.Max(screen.Left, screen.Right - width));
        int top = Math.Clamp(bounds.Top + 105, screen.Top, Math.Max(screen.Top, screen.Bottom - height));

        palette.DockEnabled = DockSides.None;
        palette.MinimumSize = new Size(275, 290);
        palette.FloatControl(new System.Windows.Rect(left, top, width, height));
        palette.Size = new Size(width, height);
        palette.Location = new Point(left, top);
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct WindowRect
    {
        public int Left, Top, Right, Bottom;
    }

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetWindowRect(IntPtr window, out WindowRect rect);
}
