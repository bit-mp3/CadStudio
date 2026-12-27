using System;
using System.Diagnostics;
using System.IO;
using System.Net.Http;
#if !NETFRAMEWORK
using System.Text.Json;
#endif
using System.Threading;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Threading;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.Wpf;

namespace CadStudio;

internal sealed class SheetPanel : Grid, IDisposable
{
    private static readonly Uri Origin = new("http://127.0.0.1:" + ServerLauncher.Port + "/");
    private static readonly string InstallFolder = Path.GetDirectoryName(typeof(SheetPanel).Assembly.Location)!;
    private static readonly bool Packaged = ServerLauncher.IsPackaged(InstallFolder);
    private sealed class EditorMismatchException(string message) : InvalidOperationException(message);
    private static readonly string DataFolder = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SheetStudio");
    private static readonly HttpClient HealthClient = new(new HttpClientHandler
    {
        UseProxy = false,
        AllowAutoRedirect = false
    }) { Timeout = TimeSpan.FromSeconds(1) };
    private static readonly SemaphoreSlim StartupLock = new(1, 1);

    private readonly CancellationTokenSource _lifetime = new();
    private readonly bool _dialog;
    private readonly Action<string>? _openTool;
    private readonly Action? _closeTool;
    private readonly StackPanel _notice;
    private readonly TextBlock _detail;
    private readonly Button _retry;
    private WebView2? _web;
    private Uri _destination;
    private bool _refreshRequested;
    private bool _connecting;
    private bool _closed;
    private bool _toolBridgeReady;
    private Action<bool>? _toolChange;
    private DispatcherTimer? _toolChangeTimeout;
    private int _toolChangeRequest;
    private int _navigationVersion;
    private int _framePlacementRequest;

    internal SheetPanel(bool dialog = false, Action<string>? openTool = null, Action? closeTool = null)
    {
        _dialog = dialog;
        _openTool = openTool;
        _closeTool = closeTool;
        _destination = PageFor("");
        Background = new SolidColorBrush(Color.FromRgb(241, 245, 249));
        _detail = new TextBlock { TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 9, 0, 14) };
        var language = NativeLanguage.Current();
        _retry = new Button { Content = language.Text("Повторить"), HorizontalAlignment = HorizontalAlignment.Left, Padding = new Thickness(12, 4, 12, 4) };
        _notice = new StackPanel
        {
            Margin = new Thickness(24),
            VerticalAlignment = VerticalAlignment.Center,
            Children =
            {
                new TextBlock { Text = language.Text("Листы и штампы"), TextWrapping = TextWrapping.Wrap, FontSize = 21, FontWeight = FontWeights.SemiBold },
                _detail,
                _retry
            }
        };
        Children.Add(_notice);
        _retry.Click += (_, _) => OpenPage();
        ShowNotice("Подключаю редактор к AutoCAD…", false);
    }

    internal void Open(string destination, bool refresh = false)
    {
        _destination = PageFor(destination);
        _refreshRequested |= refresh;
        Dispatcher.BeginInvoke(DispatcherPriority.Loaded, new Action(OpenPage));
    }

    internal bool WouldNavigate(string name) => _web?.CoreWebView2?.Source != PageFor(name).AbsoluteUri;

    internal bool PrepareToolChange(Action<bool> complete)
    {
        var core = _web?.CoreWebView2;
        if (!_toolBridgeReady || core is null)
            return false;
        if (_toolChange is not null)
            return true;

        _toolChange = complete;
        int request = ++_toolChangeRequest;
        _toolChangeTimeout = new DispatcherTimer { Interval = TimeSpan.FromSeconds(8) };
        _toolChangeTimeout.Tick += (_, _) => FinishToolChange(false);
        _toolChangeTimeout.Start();
        try
        {
            core.PostWebMessageAsJson(JsonSerializer.Serialize(new { action = "prepare-tool-change", request }));
        }
        catch (Exception error) when (error is InvalidOperationException or System.Runtime.InteropServices.COMException)
        {
            FinishToolChange(false);
            LogFailure(error);
        }
        return true;
    }

    private async void OpenPage()
    {
        if (_closed || _connecting)
            return;
        _connecting = true;
        try
        {
            bool reuse = _web?.CoreWebView2 is not null && _web.Visibility == Visibility.Visible;
            if (!reuse)
                ShowNotice("Подключаю редактор к AutoCAD…", false);
            // Recheck even when opening a tool in a previously hidden, reusable window.
            if (!reuse || Packaged)
                await EnsureServer(_lifetime.Token);
            if (_closed)
                return;
            if (reuse)
            {
                Navigate(false);
                return;
            }

            if (_web?.CoreWebView2 is null)
                await CreateBrowser();
            if (_closed)
                return;

            _web!.Visibility = Visibility.Visible;
            _notice.Visibility = Visibility.Collapsed;
            Navigate(true);
        }
        catch (OperationCanceledException) when (_closed) { }
        catch (Exception error)
        {
            if (_closed)
                return;
            RemoveBrowser();
            LogFailure(error);
            ShowNotice(error switch
            {
                EditorMismatchException => error.Message,
                FileNotFoundException => "Файлы редактора не найдены. Проверь установку панели.",
                _ => "Редактор пока недоступен. Попробуй подключиться снова."
            }, true);
        }
        finally
        {
            _connecting = false;
        }
    }

    private async Task CreateBrowser()
    {
        RemoveBrowser();
        Task initialize;
        if (_dialog)
        {
            using var dpi = new PerMonitorDpiScope();
            initialize = BeginBrowserInitialization();
        }
        else
        {
            initialize = BeginBrowserInitialization();
        }
        await initialize;
        if (_closed)
            return;

        var browser = _web!;
        var core = browser.CoreWebView2;
        core.Settings.AreDefaultContextMenusEnabled = false;
        core.Settings.AreDevToolsEnabled = false;
        core.Settings.AreHostObjectsAllowed = false;
        core.Settings.AreBrowserAcceleratorKeysEnabled = false;
        core.Settings.IsStatusBarEnabled = false;
        core.Settings.IsZoomControlEnabled = false;
        core.Settings.IsPinchZoomEnabled = false;
        browser.ZoomFactor = 1;
        core.Settings.IsWebMessageEnabled = _openTool is not null || _closeTool is not null;
        core.WebMessageReceived += ReceiveMessage;
        core.NewWindowRequested += (_, args) => args.Handled = true;
        core.PermissionRequested += (_, args) => args.State = CoreWebView2PermissionState.Deny;
        core.NavigationStarting += (_, args) =>
        {
            args.Cancel = !IsLocalPage(args.Uri);
            if (!args.Cancel)
            {
                _toolBridgeReady = false;
                _navigationVersion++;
                _framePlacementRequest = 0;
                FinishToolChange(false);
            }
        };
        core.NavigationCompleted += (_, args) =>
        {
            if (args.IsSuccess || args.WebErrorStatus == CoreWebView2WebErrorStatus.OperationCanceled)
                return;
            browser.Visibility = Visibility.Collapsed;
            ShowNotice("Связь с редактором прервалась. Попробуй подключиться снова.", true);
        };
    }

    private Task BeginBrowserInitialization()
    {
        // The palette and dialog can use different DPI contexts. WebView2 requires separate data folders in that case.
        var browser = new WebView2
        {
            CreationProperties = new CoreWebView2CreationProperties
            {
                UserDataFolder = Path.Combine(DataFolder, _dialog ? "WebView2-Dialog" : "WebView2")
            }
        };
        AutomationProperties.SetName(browser, NativeLanguage.Current().Text("Редактор листов и штампов"));
        Children.Insert(0, browser);
        _web = browser;
        return browser.EnsureCoreWebView2Async();
    }

    private void ReceiveMessage(object? sender, CoreWebView2WebMessageReceivedEventArgs args)
    {
        if (_closed || !IsLocalPage(args.Source) || args.WebMessageAsJson.Length > 512)
            return;

        try
        {
#if NETFRAMEWORK
            var message = JsonSerializer.Parse(args.WebMessageAsJson);
#else
            using var json = JsonDocument.Parse(args.WebMessageAsJson);
            var message = json.RootElement;
#endif
            if (message.ValueKind != JsonValueKind.Object || !message.TryGetProperty("action", out var action)
                || action.ValueKind != JsonValueKind.String)
                return;

            string? nameOfAction = action.GetString();
            if (nameOfAction == "open-tool" && _openTool is not null
                && message.TryGetProperty("tool", out var value) && value.ValueKind == JsonValueKind.String
                && value.GetString() is string name && ToolDialog.Presentation(name) is not null)
            {
                Dispatcher.BeginInvoke(new Action(() => { if (!_closed) _openTool(name); }));
            }
            else if (nameOfAction == "close-tool" && _closeTool is not null)
            {
                Dispatcher.BeginInvoke(new Action(() => { if (!_closed) _closeTool(); }));
            }
            else if (nameOfAction == "tool-bridge-ready" && _dialog)
            {
                _toolBridgeReady = true;
                if (_web?.CoreWebView2 is { } core && IsFramePage(args.Source))
                    PostFrameMessage(core, new { action = "frame-placement-ready", numbering = true, paperRepair = true, pdfPageSetup = true, gostFrame = true });
            }
            else if (nameOfAction == "place-frame" && _dialog && _toolBridgeReady && IsFramePage(args.Source)
                && _web?.CoreWebView2 is { } frameCore && message.TryGetProperty("request", out var frameRequest)
                && frameRequest.ValueKind == JsonValueKind.Number && frameRequest.TryGetInt32(out int frameId)
                && frameId > _framePlacementRequest)
            {
                _framePlacementRequest = frameId;
                var input = message.Clone();
                int navigation = _navigationVersion;
                Dispatcher.BeginInvoke(new Action(() => PlaceFrame(frameCore, input, frameId, navigation)));
            }
            else if (_dialog && (nameOfAction is "tool-change-ready" or "tool-change-blocked")
                && message.TryGetProperty("request", out var valueOfRequest) && valueOfRequest.ValueKind == JsonValueKind.Number
                && valueOfRequest.TryGetInt32(out int request))
            {
                Dispatcher.BeginInvoke(new Action(() =>
                {
                    if (!_closed && _toolChangeRequest == request)
                        FinishToolChange(nameOfAction == "tool-change-ready");
                }));
            }
        }
        catch (JsonException) { }
    }

    private bool IsFramePage(string address) => Uri.TryCreate(address, UriKind.Absolute, out var uri)
        && uri == PageFor("frames");

    private void PlaceFrame(CoreWebView2 core, JsonElement message, int request, int navigation)
    {
        if (_closed || navigation != _navigationVersion || _destination != PageFor("frames"))
            return;

        const string action = "frame-placement-result";
        try
        {
            object result = FramePlacement.Place(message);
            PostFrameMessage(core, new { action, request, result });
        }
        catch (FramePlacement.CadBusyException error)
        {
            PostFrameMessage(core, new { action, request, error = error.Message, code = "cad_busy" });
        }
        catch (Exception error)
        {
            LogFailure(error);
            string detail = error is ArgumentException or InvalidOperationException
                ? error.Message : "AutoCAD не завершил вставку рамки. Проверь доступность листа и формат бумаги.";
            PostFrameMessage(core, new { action, request, error = detail });
        }
    }

    private static void PostFrameMessage(CoreWebView2 core, object message)
    {
        try { core.PostWebMessageAsJson(JsonSerializer.Serialize(message)); }
        catch (Exception error) when (error is InvalidOperationException or System.Runtime.InteropServices.COMException)
        {
            LogFailure(error);
        }
    }

    private void FinishToolChange(bool ready)
    {
        _toolChangeTimeout?.Stop();
        _toolChangeTimeout = null;
        var callback = _toolChange;
        _toolChange = null;
        callback?.Invoke(ready);
    }

    private static bool IsLocalPage(string address) => Uri.TryCreate(address, UriKind.Absolute, out var uri)
        && uri.Scheme == Origin.Scheme && uri.Host == Origin.Host && uri.Port == Origin.Port && uri.UserInfo.Length == 0
        && (uri.AbsolutePath == "/" || (uri.AbsolutePath == "/utility"
            && uri.Query.StartsWith("?host=1&tool=", StringComparison.Ordinal)
            && ToolDialog.IsUtility(uri.Query.Substring("?host=1&tool=".Length))));

    private void Navigate(bool force)
    {
        var core = _web!.CoreWebView2;
        if (force || _refreshRequested || core.Source != _destination.AbsoluteUri)
        {
            _refreshRequested = false;
            core.Navigate(_destination.AbsoluteUri);
        }
    }

    private Uri PageFor(string destination)
    {
        const string query = "?compact=1&host=1";
        if (!_dialog)
            return new Uri(Origin, query + "&utilityHost=1");
        if (ToolDialog.IsUtility(destination))
            return new Uri(Origin, "/utility?host=1&tool=" + Uri.EscapeDataString(destination));
        string route = destination switch
        {
            "frames" => "&view=frames",
            "stamp" => "&view=frames&tab=stamp",
            "book" => "&view=book",
            "release" => "&view=release",
            "" => "",
            _ => "&tool=" + Uri.EscapeDataString(destination)
        };
        return new Uri(Origin, query + "&dialog=1" + route);
    }

    private static async Task EnsureServer(CancellationToken cancellation)
    {
        await StartupLock.WaitAsync(cancellation).ConfigureAwait(false);
        try
        {
            await StartServerIfNeeded(cancellation).ConfigureAwait(false);
        }
        finally
        {
            StartupLock.Release();
        }
    }

    private static async Task StartServerIfNeeded(CancellationToken cancellation)
    {
        if (await ServerReady(cancellation).ConfigureAwait(false))
            return;

        using var server = Process.Start(ServerLauncher.Prepare(InstallFolder));

        for (int attempt = 0; attempt < 30; attempt++)
        {
            await Task.Delay(250, cancellation).ConfigureAwait(false);
            if (await ServerReady(cancellation).ConfigureAwait(false))
                return;
        }
        throw new InvalidOperationException("Локальный редактор не ответил на /health.");
    }

    private static async Task<bool> ServerReady(CancellationToken cancellation)
    {
        try
        {
            using var response = await HealthClient.GetAsync(new Uri(Origin, "health"), cancellation).ConfigureAwait(false);
            if (!response.IsSuccessStatusCode)
                return false;
#if NETFRAMEWORK
            string body = await response.Content.ReadAsStringAsync().ConfigureAwait(false);
            cancellation.ThrowIfCancellationRequested();
            var root = JsonSerializer.Parse(body);
#else
            using var body = await response.Content.ReadAsStreamAsync(cancellation).ConfigureAwait(false);
            using var json = await JsonDocument.ParseAsync(body, cancellationToken: cancellation).ConfigureAwait(false);
            var root = json.RootElement;
#endif
            return CheckEditor(root, Packaged);
        }
        catch (HttpRequestException) { return false; }
        catch (JsonException) { return false; }
        catch (OperationCanceledException) when (!cancellation.IsCancellationRequested) { return false; }
    }

    private static bool CheckEditor(JsonElement root, bool packaged)
    {
        if (root.ValueKind != JsonValueKind.Object || !root.TryGetProperty("app", out var name)
            || name.ValueKind != JsonValueKind.String || name.GetString() != "sheet-studio")
            return false;
        if (!packaged)
            return true;
        if (!root.TryGetProperty("version", out var version) || version.ValueKind != JsonValueKind.String
            || version.GetString() != ServerLauncher.Version || !root.TryGetProperty("ownerPid", out var owner)
            || owner.ValueKind != JsonValueKind.Number || !owner.TryGetInt32(out int pid) || pid <= 0)
            throw new EditorMismatchException("Запущена другая версия редактора или отдельная копия без связи с AutoCAD. Закрой её и нажми «Повторить».");
        if (pid != ServerLauncher.OwnerPid)
            throw new EditorMismatchException("Редактор уже открыт в другом экземпляре AutoCAD. Продолжи работу там или сохрани чертежи, закрой тот экземпляр и нажми «Повторить».");
        return true;
    }

    private void ShowNotice(string message, bool canRetry)
    {
        var language = NativeLanguage.Current();
        _notice.FlowDirection = language.RightToLeft ? FlowDirection.RightToLeft : FlowDirection.LeftToRight;
        _detail.Text = language.Text(message);
        _retry.Content = language.Text("Повторить");
        _retry.Visibility = canRetry ? Visibility.Visible : Visibility.Collapsed;
        _notice.Visibility = Visibility.Visible;
    }

    private void RemoveBrowser()
    {
        _toolBridgeReady = false;
        FinishToolChange(false);
        if (_web is null)
            return;
        if (_web.CoreWebView2 is { } core)
            core.WebMessageReceived -= ReceiveMessage;
        Children.Remove(_web);
        _web.Dispose();
        _web = null;
    }

    public void Dispose()
    {
        if (_closed)
            return;
        _closed = true;
        _lifetime.Cancel();
        RemoveBrowser();
        _lifetime.Dispose();
    }

    internal static void LogFailure(Exception error)
    {
        try
        {
            Directory.CreateDirectory(DataFolder);
            File.AppendAllText(Path.Combine(DataFolder, "palette.log"),
                $"{DateTimeOffset.Now:O} {error}{Environment.NewLine}");
        }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
    }
}
