// Window owned by nanoCAD or by AutoCAD releases without a managed palette.
// Uses the same local editor, the same WebView2 runtime and the COM drawing path.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using CadStudio;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: System.Reflection.AssemblyVersion("3.0.0.0")]
[assembly: System.Reflection.AssemblyProduct("CadStudio")]
[assembly: System.Reflection.AssemblyDescription("CadStudio for AutoCAD and nanoCAD")]

internal sealed class CadWindow : Form
{
    static bool nano;
    static string Origin { get { return nano ? "http://127.0.0.1:8767" : "http://127.0.0.1:8766"; } }
    static string Root { get { return Origin + "/?compact=1&host=1"; } }
    static string Dialog { get { return Root + "&dialog=1"; } }
    static readonly JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength = 4096, RecursionLimit = 12 };
    static readonly Dictionary<string, CadWindow> Windows = new Dictionary<string, CadWindow>();
    static int processId;
    static AcadOwner acad;
    static readonly string Folder = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, ".."));

    sealed class AcadOwner : IWin32Window
    {
        public IntPtr Handle { get; set; }
    }

    [DllImport("user32.dll")]
    static extern uint GetWindowThreadProcessId(IntPtr handle, out int pid);
    [DllImport("user32.dll")]
    static extern bool SetProcessDPIAware();

    static string Route(string tool)
    {
        switch (tool) {
            case "palette": return Root + "&utilityHost=1";
            case "frames": return Dialog + "&view=frames";
            case "stamp": return Dialog + "&view=frames&tab=stamp";
            case "book": return Dialog + "&view=book";
            case "release": return Dialog + "&view=release";
            case "room": case "check": case "size": case "node": case "balance": case "route": case "label": case "axon": case "network": case "water": case "drain": case "heat": case "model":
                return Origin + "/utility?host=1&tool=" + tool;
            case "CSTMULTIROTATE": case "CSTMULTISCALE": case "CSTMULTIMIRROR": case "CSTMULTIOFFSET":
            case "CSTSETZ": case "CADSTUDIOLENGTH": case "CSTTOTALAREA":
                return Dialog + "&tool=" + tool;
            default: return null;
        }
    }

    static async Task<bool> IsReady()
    {
        var request = (HttpWebRequest)WebRequest.Create(Origin + "/health");
        request.Proxy = null;
        request.AllowAutoRedirect = false;
        try {
            var responseTask = request.GetResponseAsync();
            if (await Task.WhenAny(responseTask, Task.Delay(1800)) != responseTask)
                request.Abort();
            using (var response = await responseTask)
            using (var reader = new StreamReader(response.GetResponseStream())) {
                var data = Json.Deserialize<Dictionary<string, object>>(await reader.ReadToEndAsync());
                return (string)data["app"] == "sheet-studio" && (string)data["version"] == "3.0.0"
                    && (string)data["cadHost"] == (nano ? "nanocad" : "autocad")
                    && Convert.ToInt32(data["ownerPid"]) == processId;
            }
        } catch (WebException) { return false; }
        catch (KeyNotFoundException) { return false; }
        catch (ArgumentException) { return false; }
        catch (InvalidOperationException) { return false; }
    }

    static ProcessStartInfo ServerStart(int pid)
    {
        string app = Path.Combine(Folder, "app");
        return new ProcessStartInfo(Path.Combine(Folder, "runtime", "pythonw.exe"),
            "-B \"" + Path.Combine(app, "server.py") + "\"" +
            (nano ? " --host-cad nanocad --port 8767" : " --port 8766") + " --owner-pid " +
            pid.ToString(CultureInfo.InvariantCulture)) {
                WorkingDirectory = app, UseShellExecute = false, CreateNoWindow = true
            };
    }

    static async Task StartEditor()
    {
        if (await IsReady()) return;
        using (var process = Process.Start(ServerStart(processId))) {
            for (int i = 0; i < 50; i++) {
                await Task.Delay(150);
                if (await IsReady()) return;
            }
        }
        string failed = NativeLanguage.ForHost(nano).Text("Не удалось подключиться к редактору. Проверьте, открыт ли только один экземпляр AutoCAD и свободен ли порт 8766.");
        throw new InvalidOperationException(nano ? failed.Replace("AutoCAD","nanoCAD").Replace("8766","8767") : failed);
    }

    readonly WebView2 web = new WebView2();
    readonly string target, address;
    bool ready, saving, saved;
    readonly Timer timeout = new Timer { Interval = 8000 };

    CadWindow(string tool)
    {
        target = tool;
        address = Route(tool);
        Text = "CadStudio";
        Size size = new Size(480, 540);
        switch (tool) {
            case "palette": Text = "Чертежи"; size = new Size(335, 450); break;
            case "frames": Text = "Форматки"; size = new Size(555, 585); break;
            case "stamp": Text = "Штампы"; size = new Size(705, 650); break;
            case "book": Text = "Ведомость листов"; size = new Size(670, 520); break;
            case "release": Text = "Выпуск комплекта"; size = new Size(990, 680); break;
            case "axon": Text = "Аксонометрия"; size = new Size(974, 726); break;
            case "network": Text = "Аэродинамика и спецификация"; size = new Size(1080, 770); break;
            case "water": Text = "Водоснабжение"; size = new Size(1130, 810); break;
            case "drain": Text = "Канализация"; size = new Size(1130, 810); break;
            case "heat": Text = "Отопление"; size = new Size(1130, 810); break;
            case "model": Text = "Инженерная модель"; size = new Size(1180, 820); break;
            case "room": Text = "Площадь комнаты"; size = new Size(540, 730); break;
            case "check": Text = "Проверка трасс"; size = new Size(560, 760); break;
            case "CSTMULTIROTATE": Text = "Мультиповорот"; break;
            case "CSTMULTISCALE": Text = "Мультимасштаб"; break;
            case "CSTMULTIMIRROR": Text = "Мультизеркало"; break;
            case "CSTMULTIOFFSET": Text = "Мультисмещение"; break;
            case "CSTSETZ": Text = "Задать высоту"; break;
            case "CADSTUDIOLENGTH": Text = "Сумма длин"; break;
            case "CSTTOTALAREA": Text = "Сумма площадей"; break;
            default:
                if (address.StartsWith(Origin + "/utility")) {
                    Text = "Вентиляция"; size = new Size(520, 800);
                }
                break;
        }
        Text = NativeLanguage.ForHost(nano).Text(Text);
        if (nano) Text += " · nanoCAD";
        ShowInTaskbar = false;
        FormBorderStyle = FormBorderStyle.SizableToolWindow;
        StartPosition = FormStartPosition.Manual;
        Rectangle bounds = Screen.FromHandle(acad.Handle).WorkingArea;
        float scale;
        using (Graphics screen = Graphics.FromHwnd(acad.Handle)) scale = screen.DpiX / 96f;
        Size = new Size(Math.Min((int)(size.Width * scale), bounds.Width - 16),
                        Math.Min((int)(size.Height * scale), bounds.Height - 16));
        MinimumSize = new Size(Math.Min(322, Width), Math.Min(315, Height));
        Location = new Point(bounds.Left + (target == "palette" ? 8 : (bounds.Width - Width) / 2),
                             bounds.Top + (bounds.Height - Height) / 2);
        web.Dock = DockStyle.Fill;
        web.CreationProperties = new CoreWebView2CreationProperties {
            UserDataFolder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                          "SheetStudio", nano ? "WebView2-nanoCAD" : "WebView2-Compat")
        };
        Controls.Add(web);
        timeout.Tick += delegate { timeout.Stop(); saving = false; };
    }

    protected override async void OnShown(EventArgs args)
    {
        base.OnShown(args);
        try {
            await StartEditor();
            if (IsDisposed) return;
            await web.EnsureCoreWebView2Async();
            if (IsDisposed) return;
            var core = web.CoreWebView2;
            core.Settings.IsWebMessageEnabled = true;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.AreDefaultContextMenusEnabled = false;
            core.Settings.AreHostObjectsAllowed = false;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.IsZoomControlEnabled = false;
            core.NavigationStarting += (s,e) => e.Cancel = e.Uri != address;
            core.NewWindowRequested += (s,e) => e.Handled = true;
            core.PermissionRequested += (s,e) => e.State = CoreWebView2PermissionState.Deny;
            core.WebMessageReceived += Message;
            core.Navigate(address);
        } catch (Exception error) {
            if (IsDisposed) return;
            MessageBox.Show(this, error.Message, "CadStudio", MessageBoxButtons.OK, MessageBoxIcon.Error);
            saved = true;
            Close();
        }
    }

    void Message(object sender, CoreWebView2WebMessageReceivedEventArgs args)
    {
        // The stamp editor can update its query string without loading a new page.
        if (args.WebMessageAsJson.Length > 512 || IsDisposed) return;
        if (args.Source != address && !(address.StartsWith(Root, StringComparison.Ordinal) &&
            args.Source.StartsWith(Origin + "/?", StringComparison.Ordinal))) return;
        Dictionary<string, object> msg;
        try { msg = Json.Deserialize<Dictionary<string, object>>(args.WebMessageAsJson); }
        catch (ArgumentException) { return; }
        catch (InvalidOperationException) { return; }
        object value;
        if (msg == null || !msg.TryGetValue("action", out value)) return;
        switch (value as string) {
            case "open-tool":
                if (!msg.TryGetValue("tool", out value)) return;
                string name = value as string;
                if (Route(name) != null && (target == "palette" || name == "room" || name == "check"))
                    BeginInvoke(new Action(() => Open(name)));
                break;
            case "close-tool":
                BeginInvoke(new Action(Close));
                break;
            case "tool-bridge-ready": ready = true; break;
            case "tool-change-blocked": timeout.Stop(); saving = false; break;
            case "tool-change-ready":
                if (!saving) break;
                saved = true;
                BeginInvoke(new Action(Close));
                break;
        }
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (ready && !saved && (target == "frames" || target == "stamp" || target == "balance" || target == "release" ||
            target == "route" || target == "label" || target == "size" || target == "node" || target == "axon" || target == "network" || target == "water" || target == "drain" || target == "heat" || target == "model") &&
            e.CloseReason == CloseReason.UserClosing) {
            e.Cancel = true;
            if (!saving) {
                saving = true;
                timeout.Start();
                web.CoreWebView2.PostWebMessageAsJson("{\"action\":\"prepare-tool-change\",\"request\":1}");
            }
        }
        base.OnFormClosing(e);
    }

    protected override void OnFormClosed(FormClosedEventArgs e)
    {
        timeout.Dispose();
        Windows.Remove(target);
        base.OnFormClosed(e);
        if (Windows.Count == 0) Application.ExitThread();
    }

    static void Open(string name)
    {
        CadWindow window;
        if (!Windows.TryGetValue(name, out window)) {
            window = new CadWindow(name);
            Windows.Add(name, window);
            window.Show(acad);
        }
        if (window.WindowState == FormWindowState.Minimized) window.WindowState = FormWindowState.Normal;
        window.Activate();
    }

    static bool Check()
    {
        foreach (string tool in new [] { "palette", "frames", "stamp", "book", "release", "room", "check", "size", "node",
            "balance", "route", "label", "axon", "network", "water", "drain", "heat", "model", "CSTMULTIROTATE", "CSTMULTISCALE", "CSTMULTIMIRROR",
            "CSTMULTIOFFSET", "CSTSETZ", "CADSTUDIOLENGTH", "CSTTOTALAREA" }) {
            string url = Route(tool);
            if (url == null || new Uri(url).GetLeftPart(UriPartial.Authority) != Origin) return false;
        }
        if (NativeLanguage.Parse("{\"language\":\"de\"}").Text("Штампы") != "Schriftfelder" ||
            NativeLanguage.Parse("{bad").Text("Чертежи") != "Чертежи") return false;
        var launch = ServerStart(123);
        bool ok = Route("check") == Origin + "/utility?host=1&tool=check" &&
            Route("unknown") == null && File.Exists(launch.FileName) &&
            File.Exists(Path.Combine(launch.WorkingDirectory, "server.py")) &&
            launch.Arguments.EndsWith("--port 8766 --owner-pid 123");
        nano = true;
        return ok && Origin == "http://127.0.0.1:8767" &&
            Route("palette").StartsWith(Origin + "/?compact=1") &&
            Route("water") == Origin + "/utility?host=1&tool=water" &&
            ServerStart(124).Arguments.EndsWith("--host-cad nanocad --port 8767 --owner-pid 124");
    }

    static IntPtr FindNano()
    {
        Process[] hosts = null;
        try {
            hosts = Process.GetProcessesByName("nCad");
            if (hosts.Length != 1 || hosts[0].HasExited) return IntPtr.Zero;
            return hosts[0].MainWindowHandle;
        } catch (InvalidOperationException) { return IntPtr.Zero; }
        finally { if (hosts != null) foreach (Process item in hosts) item.Dispose(); }
    }

    [STAThread]
    static int Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--check") return Check() ? 0 : 1;
        if (args.Length == 1 && args[0] == "--nanocad") {
            nano = true;
            IntPtr frame;
            try { frame = FindNano(); }
            catch (Exception) {
                MessageBox.Show(NativeLanguage.ForHost(true).Text("Не удалось подключиться к nanoCAD. Запустите обе программы от одного пользователя с одинаковыми правами."),
                                "CadStudio", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return 3;
            }
            if (frame == IntPtr.Zero) {
                MessageBox.Show(NativeLanguage.ForHost(true).Text("Откройте один экземпляр nanoCAD с чертежом и повторите запуск палитры."),
                                "CadStudio", MessageBoxButtons.OK, MessageBoxIcon.Information);
                return 3;
            }
            args = new [] {frame.ToInt64().ToString(CultureInfo.InvariantCulture), "palette"};
        }
        long handle;
        if (args.Length != 2 || !long.TryParse(args[0], out handle) || handle == 0 || Route(args[1]) == null)
            return 2;
        acad = new AcadOwner { Handle = new IntPtr(handle) };
        if (GetWindowThreadProcessId(acad.Handle, out processId) == 0) return 3;
        try {
            using (var host = Process.GetProcessById(processId)) {
                if (!string.Equals(host.ProcessName, nano ? "nCad" : "acad", StringComparison.OrdinalIgnoreCase)) return 4;
                // A second use of the nanoCAD shortcut raises the existing palette, even
                // when only one of its child tools remains open. Scope by Windows session and host.
                bool first = true;
                using (var signal = !nano ? null : new System.Threading.EventWaitHandle(false,
                    System.Threading.EventResetMode.AutoReset, @"Local\CadStudio.Nano." +
                    processId.ToString(CultureInfo.InvariantCulture), out first))
                {
                    if (!first) { signal.Set(); return 0; }
                    SetProcessDPIAware();
                    Application.EnableVisualStyles();
                    Application.SetCompatibleTextRenderingDefault(false);
                    using (var follow = new Timer { Interval = nano ? 400 : 1500 })
                    {
                        follow.Tick += delegate {
                            if (host.HasExited) Application.ExitThread();
                            else if (signal != null && signal.WaitOne(0)) Open("palette");
                        };
                        follow.Start();
                        Open(args[1]);
                        Application.Run();
                    }
                }
            }
        } catch (Exception) {
            if (nano)
                MessageBox.Show(NativeLanguage.ForHost(true).Text("Не удалось подключиться к nanoCAD. Запустите обе программы от одного пользователя с одинаковыми правами."),
                                "CadStudio", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return 5;
        }
        return 0;
    }
}
