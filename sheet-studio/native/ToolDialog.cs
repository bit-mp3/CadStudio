using System;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Threading;
using AcadApp = Autodesk.AutoCAD.ApplicationServices.Core.Application;
using Screen = System.Windows.Forms.Screen;

namespace CadStudio;

internal readonly record struct ToolPresentation(string Title, double Width, double Height);

internal sealed class ToolDialog : Window
{
    private readonly SheetPanel _panel;
    private readonly IntPtr _owner;
    private ToolPresentation _tool;
    private string _name = "";
    private bool _shown;
    private bool _hiddenForReuse;
    private bool _closeDirectly;

    private ToolDialog(IntPtr owner, ToolPresentation tool)
    {
        _owner = owner;
        _panel = new SheetPanel(dialog: true, closeTool: HideTool, openTool: PalettePlugin.ShowCompanion);
        Content = _panel;
        ShowInTaskbar = false;
        WindowStyle = WindowStyle.ToolWindow;
        WindowStartupLocation = WindowStartupLocation.Manual;
        new WindowInteropHelper(this).Owner = owner;
        SetPresentation(tool);
    }

    internal static ToolDialog ShowOwned(IntPtr owner, ToolPresentation tool)
    {
        using var dpi = new PerMonitorDpiScope();
        var dialog = new ToolDialog(owner, tool);
        try
        {
            // Create the WPF and browser parents under the same per-monitor DPI policy.
            new WindowInteropHelper(dialog).EnsureHandle();
            AcadApp.ShowModelessWindow(owner, dialog, false);
            return dialog;
        }
        catch
        {
            dialog.CloseDirectly();
            throw;
        }
    }

    protected override void OnContentRendered(EventArgs e)
    {
        base.OnContentRendered(e);
        if (_shown)
            return;
        _shown = true;
        CenterOnCurrentOwnerBounds();
    }

    internal void Open(string name, ToolPresentation tool)
    {
        if (!_hiddenForReuse && HasDraft && _panel.WouldNavigate(name)
            && _panel.PrepareToolChange(ready => { if (ready) OpenDirectly(name, tool); }))
            return;
        OpenDirectly(name, tool);
    }

    private bool HasDraft => _name is "frames" or "stamp" or "release" || IsUtility(_name);

    private void OpenDirectly(string name, ToolPresentation tool)
    {
        bool reopening = _hiddenForReuse;
        _name = name;
        if (reopening || _tool != tool)
        {
            SetPresentation(tool, useOwnerBounds: reopening);
            if (!reopening)
                Dispatcher.BeginInvoke(DispatcherPriority.Loaded, new Action(KeepOnScreen));
        }
        if (WindowState == WindowState.Minimized)
            WindowState = WindowState.Normal;
        _panel.Open(name, refresh: reopening);
        if (reopening)
        {
            using var dpi = new PerMonitorDpiScope();
            AcadApp.ShowModelessWindow(_owner, this, false);
            _hiddenForReuse = false;
            Dispatcher.BeginInvoke(DispatcherPriority.Loaded, new Action(CenterOnCurrentOwnerBounds));
        }
        Activate();
    }

    private void HideTool()
    {
        if (!IsVisible)
            return;
        _hiddenForReuse = true;
        Hide();
    }

    internal void CloseDirectly()
    {
        _closeDirectly = true;
        try { Close(); }
        finally { _closeDirectly = false; }
    }

    protected override void OnClosing(System.ComponentModel.CancelEventArgs e)
    {
        if (!_closeDirectly && !Dispatcher.HasShutdownStarted)
        {
            e.Cancel = true;
            if (!HasDraft || !_panel.PrepareToolChange(ready => { if (ready) HideTool(); }))
                Dispatcher.BeginInvoke(DispatcherPriority.Normal, new Action(HideTool));
        }
        base.OnClosing(e);
    }

    protected override void OnClosed(EventArgs e)
    {
        _panel.Dispose();
        base.OnClosed(e);
    }

    private void SetPresentation(ToolPresentation tool, bool useOwnerBounds = false)
    {
        _tool = tool;
        Title = NativeLanguage.Current().Text(tool.Title);
        var dialog = new WindowInteropHelper(this).Handle;
        var handle = useOwnerBounds || dialog == IntPtr.Zero ? _owner : dialog;
        var area = Screen.FromHandle(handle).WorkingArea;
        double dpiScale = Math.Max(96.0, GetDpiForWindow(handle)) / 96.0;
        Width = Math.Min(tool.Width, area.Width / dpiScale - 32);
        Height = Math.Min(tool.Height, area.Height / dpiScale - 32);
        MinWidth = Math.Min(360, Width);
        MinHeight = Math.Min(315, Height);
        MaxWidth = area.Width / dpiScale;
        MaxHeight = area.Height / dpiScale;
    }

    private void CenterOnCurrentOwnerBounds()
    {
        var dialog = new WindowInteropHelper(this).Handle;
        // Keep the measurements and move in the same DPI context, including on mixed-DPI displays.
        using var dpi = new PerMonitorDpiScope();
        if (!GetWindowRect(_owner, out var ownerBounds) || !GetWindowRect(dialog, out var dialogBounds))
            return;

        // AutoCAD can retain restored bounds while maximized. Read the current HWND bounds.
        var area = Screen.FromHandle(_owner).WorkingArea;
        MoveToCenter(dialog, ownerBounds, dialogBounds, area);
        if (GetWindowRect(dialog, out var resized) && (resized.Width != dialogBounds.Width || resized.Height != dialogBounds.Height))
            MoveToCenter(dialog, ownerBounds, resized, area);
    }

    private static void MoveToCenter(IntPtr dialog, WindowRect owner, WindowRect size, System.Drawing.Rectangle area)
    {
        int x = owner.Left + (owner.Width - size.Width) / 2;
        int y = owner.Top + (owner.Height - size.Height) / 2;
        MoveInsideArea(dialog, size, area, x, y);
    }

    private void KeepOnScreen()
    {
        using var dpi = new PerMonitorDpiScope();
        var dialog = new WindowInteropHelper(this).Handle;
        if (GetWindowRect(dialog, out var bounds))
            MoveInsideArea(dialog, bounds, Screen.FromHandle(dialog).WorkingArea, bounds.Left, bounds.Top);
    }

    private static void MoveInsideArea(IntPtr dialog, WindowRect bounds, System.Drawing.Rectangle area, int x, int y)
    {
        x = Math.Max(area.Left, Math.Min(x, area.Right - bounds.Width));
        y = Math.Max(area.Top, Math.Min(y, area.Bottom - bounds.Height));
        if (x == bounds.Left && y == bounds.Top)
            return;
        const uint NoSize = 0x0001, NoZOrder = 0x0004, NoActivate = 0x0010;
        SetWindowPos(dialog, IntPtr.Zero, x, y, 0, 0, NoSize | NoZOrder | NoActivate);
    }

    internal static bool IsCompanion(string name) => name is "room" or "check";

    internal static bool IsUtility(string name) =>
        IsCompanion(name) || name is "balance" or "size" or "route" or "node" or "label" or "axon" or "network" or "water" or "drain" or "heat" or "model";

    internal static ToolPresentation? Presentation(string name) => name switch
    {
        "frames" => new("Форматки", 555, 585),
        "stamp" => new("Штампы", 705, 650),
        "book" => new("Ведомость листов", 670, 520),
        "release" => new("Выпуск комплекта", 990, 680),
        "axon" => new("Аксонометрия", 974, 726),
        "network" => new("Аэродинамика и спецификация", 1080, 770),
        "water" => new("Водоснабжение", 1130, 810),
        "drain" => new("Канализация", 1130, 810),
        "heat" => new("Отопление", 1130, 810),
        "model" => new("Инженерная модель", 1180, 820),
        "room" => new("Площадь комнаты", 540, 730),
        "check" => new("Проверка трасс", 560, 760),
        "balance" or "size" or "route" or "node" or "label" => new("Вентиляция", 520, 800),
        "CSTMULTIROTATE" => new("Мультиповорот", 475, 500),
        "CSTMULTISCALE" => new("Мультимасштаб", 475, 500),
        "CSTMULTIMIRROR" => new("Мультизеркало", 475, 500),
        "CSTMULTIOFFSET" => new("Мультисмещение", 475, 500),
        "CSTSETZ" => new("Задать высоту", 475, 500),
        "CADSTUDIOLENGTH" => new("Сумма длин", 475, 500),
        "CSTTOTALAREA" => new("Сумма площадей", 475, 500),
        _ => null
    };

    [DllImport("user32.dll")]
    private static extern uint GetDpiForWindow(IntPtr window);

    [StructLayout(LayoutKind.Sequential)]
    private struct WindowRect
    {
        public int Left, Top, Right, Bottom;
        public readonly int Width => Right - Left;
        public readonly int Height => Bottom - Top;
    }

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetWindowRect(IntPtr window, out WindowRect bounds);

    [DllImport("user32.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool SetWindowPos(IntPtr window, IntPtr after, int x, int y, int width, int height, uint flags);
}

internal readonly struct PerMonitorDpiScope : IDisposable
{
    private static readonly IntPtr PerMonitorAwareV2 = new(-4);
    private readonly IntPtr _previous;

    public PerMonitorDpiScope() => _previous = SetThreadDpiAwarenessContext(PerMonitorAwareV2);

    public void Dispose()
    {
        if (_previous != IntPtr.Zero)
            SetThreadDpiAwarenessContext(_previous);
    }

    [DllImport("user32.dll")]
    private static extern IntPtr SetThreadDpiAwarenessContext(IntPtr dpiContext);
}
