using System;
using System.IO;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;
using System.Threading;
using System.Threading.Tasks;
using System.Diagnostics;
using System.Reflection;
using System.ComponentModel;

[assembly: AssemblyVersion("3.0.0.0")]
[assembly: AssemblyProduct("CadStudio")]
[assembly: AssemblyTitle("CadStudio Update Center")]

namespace CadStudio
{
    internal sealed class TrayApp : ApplicationContext
    {
        private const string Instance = @"Local\CadStudio.Tray.1";
        private static readonly string Root = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "..", ".."));
        private readonly string cache = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "SheetStudio", "Updates");
        private readonly UpdateFeed feed;
        private readonly Preferences settings;
        private readonly TrayStrings t;
        private readonly UpdateCenter form;
        private readonly EventWaitHandle requested;
        private readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer { Interval=900 };
        private readonly ContextMenuStrip menu = new ContextMenuStrip();
        private readonly ToolStripMenuItem automatic, check;
        private readonly NotifyIcon icon = new NotifyIcon();
        private readonly Icon normal = Art.Logo(false), news = Art.Logo(true);
        private UpdatePlan plan;
        private bool busy;
        private DateTime poll;

        [STAThread]
        public static int Main(string[] args)
        {
            if (args.Length == 1 && args[0] == "--check")
            {
                var installed = new UpdatePlan(Root,null,null);
                return installed.Broken || installed.Installed["core"] != Assembly.GetExecutingAssembly().GetName().Version.ToString(3)
                    || typeof(ManifestTrust).Assembly.GetManifestResourceInfo("PublisherKey.xml") == null
                    || new TrayStrings("ru")["install"] == "install" ? 1 : 0;
            }
            bool show = args.Length == 0 || args[0] == "--show";
            if (!show && args[0] != "--tray") return 2;
            bool first;
            using (var signal = new EventWaitHandle(false,EventResetMode.AutoReset,Instance + ".Show"))
            using (var gate = new Mutex(false, Instance, out first))
            {
                if (!first) { if (show) signal.Set(); return 0; }
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                using (var app = new TrayApp(signal,show)) Application.Run(app);
            }
            return 0;
        }

        private TrayApp(EventWaitHandle signal,bool show)
        {
            requested = signal;
            settings = Preferences.Load(cache);
            feed = new UpdateFeed(cache);
            t = TrayStrings.Current();
            plan = new UpdatePlan(Root,null,null);
            form = new UpdateCenter(t,settings.Automatic);
            var handle = form.Handle;
            menu.RightToLeft = t.Rtl ? RightToLeft.Yes : RightToLeft.No;
            menu.Items.Add("CadStudio   /   " + t["title"], null, (s,e) => Open());
            menu.Items.Add(new ToolStripSeparator());
            check = (ToolStripMenuItem)menu.Items.Add(t["check"],null,(s,e) => { Open(false); Check(); });
            automatic = (ToolStripMenuItem)menu.Items.Add(t["auto"],null,(s,e) => Toggle(!settings.Automatic));
            automatic.Checked = settings.Automatic;
            menu.Items.Add(t["notes"],null,(s,e) => Notes());
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add(t["exit"],null,(s,e) => {
                if (busy) { Open(false); form.Notice("active"); }
                else ExitThread();
            });
            icon.ContextMenuStrip = menu;
            icon.Text = "CadStudio";
            icon.Icon = normal;
            icon.MouseClick += (s,e) => { if (e.Button == MouseButtons.Left) Open(); };
            icon.BalloonTipClicked += (s,e) => Open();
            icon.Visible = true;
            form.Automatic.Click += (s,e) => Toggle(form.Automatic.Checked);
            form.Check.Click += (s,e) => Check();
            form.Choose += Choose;
            form.Notes.Click += (s,e) => Notes();
            timer.Tick += (s,e) => {
                if (requested.WaitOne(0)) Open();
                if (busy || DateTime.UtcNow < poll) return;
                poll = DateTime.UtcNow.AddMinutes(5);
                if (settings.Due(DateTime.UtcNow) && !(form.Visible && plan.Ready.Count != 0)) Check();
            };
            timer.Start();
            form.BeginInvoke(new Action(() => {
                Draw("");
                if (show) form.Present();
                Reload(true);
            }));
        }

        private void Toggle(bool value)
        {
            settings.Automatic = value;
            if (!settings.Save(cache))
            {
                settings.Automatic = !value;
                Open(false);
                form.Notice("autoFail");
            }
            form.Automatic.Checked = automatic.Checked = settings.Automatic;
            poll = DateTime.MinValue;
        }

        private void Notes()
        {
            try
            {
                Process.Start(new ProcessStartInfo("https://github.com/bit-mp3/CadStudio/releases/latest")
                    { UseShellExecute=true });
            }
            catch (Exception) { Open(false); form.Notice("openFail"); }
        }

        private void Draw(string message)
        {
            check.Enabled = !busy;
            form.Render(plan,settings,busy,message);
            icon.Icon = plan.Offers.Count == 0 ? normal : news;
            icon.Text = plan.Offers.Count == 0 ? "CadStudio" : "CadStudio  ·  " + t["available"];
        }

        private void Open(bool refresh = true)
        {
            form.Present();
            if (refresh && !busy) Reload();
        }

        private async void Reload(bool startup = false)
        {
            if (busy) return;
            busy = true;
            Draw("");
            try { plan = await Task.Run(() => new UpdatePlan(Root,feed.Cached(),feed)); }
            catch (Exception) { plan = new UpdatePlan(Root,null,null); }
            busy = false;
            Draw(settings.Success < settings.Attempt && settings.Attempt > 0 ? "offline" : "");
            // Verify local packages before any network request. Keep the buttons usable
            // when the user has opened the window specifically to install offline.
            if (startup && plan.Ready.Count > 0) poll = DateTime.UtcNow.AddMinutes(5);
            else if (startup && settings.Due(DateTime.UtcNow)) Check();
        }

        private async void Check()
        {
            if (busy) return;
            busy = true;
            settings.Attempt = DateTime.UtcNow.Ticks;
            settings.Save(cache);
            Draw("checking");
            var message = "";
            try
            {
                plan = await Task.Run(() => {
                    if (!System.Net.NetworkInformation.NetworkInterface.GetIsNetworkAvailable())
                        throw new System.Net.WebException();
                    return new UpdatePlan(Root,feed.Check(),feed);
                });
                settings.Success = DateTime.UtcNow.Ticks;
                if (plan.Offers.Count > 0 && settings.Notified != plan.Manifest.Release)
                {
                    if (!form.Visible)
                        icon.ShowBalloonTip(9000,"CadStudio  ·  " + t["available"],
                            String.Join(", ",plan.Offers.Keys.Select(id => t[id])) + Environment.NewLine + t["offer"],
                            ToolTipIcon.Info);
                    settings.Notified = plan.Manifest.Release;
                }
                if (!settings.Save(cache)) message = "autoFail";
            }
            catch (Exception error)
            {
                message = error is InvalidDataException ? "invalid" : "offline";
            }
            if (message == "offline" || message == "invalid")
            {
                try { plan = await Task.Run(() => new UpdatePlan(Root,feed.Cached(),feed)); }
                catch (Exception) { plan = new UpdatePlan(Root,null,null); }
            }
            busy = false;
            Draw(message);
        }

        internal static bool CadRunning()
        {
            try
            {
                foreach (var name in new[] { "acad", "nCad", "CadStudio.Window" })
                {
                    var processes = Process.GetProcessesByName(name);
                    foreach (var item in processes) item.Dispose();
                    if (processes.Length != 0) return true;
                }
                return false;
            }
            catch (Exception) { return true; }
        }

        private async void Choose(string id)
        {
            FeedPackage item;
            if (busy || !plan.Offers.TryGetValue(id,out item)) return;
            bool install = plan.Ready.Contains(id);
            if (install && CadRunning()) { form.Notice("blocked"); return; }
            busy = true;
            Draw(install ? "opening" : "");
            string message = "";
            try
            {
                var manifest = plan.Manifest;
                if (!install)
                {
                    int progress = -1;
                    IProgress<int> percent = new Progress<int>(value => { if (busy) form.Progress(id,value); });
                    await Task.Run(() => feed.Download(manifest,item,bytes => {
                        int value = (int)(100L * bytes / item.Bytes);
                        if (progress != value) { progress = value; percent.Report(value); }
                    }));
                    message = "ready";
                }
                else
                {
                    var fresh = new UpdatePlan(Root,manifest,null);
                    if (!fresh.Offers.ContainsKey(id)) throw new InvalidDataException();
                    Process installer;
                    using (var file = await Task.Run(() => feed.OpenVerified(manifest,item)))
                    {
                        if (file == null) throw new InvalidDataException();
                        if (CadRunning()) { busy = false; Draw("blocked"); return; }
                        installer = Process.Start(new ProcessStartInfo(file.Name) {
                            UseShellExecute=true, WorkingDirectory=Path.GetDirectoryName(file.Name) });
                        if (installer == null) throw new InvalidOperationException();
                    }
                    using (installer)
                    {
                        // Only the full installer needs to replace the running tray executable.
                        if (id == "core") { ExitThread(); return; }
                        Draw("installing");
                        await Task.Run(() => installer.WaitForExit());
                        message = installer.ExitCode == 0 ? "updated" : "canceled";
                    }
                }
            }
            catch (InvalidDataException) { message = "invalid"; }
            catch (Win32Exception error) { message = error.NativeErrorCode == 1223 ? "canceled" : "openFail"; }
            catch (Exception) { message = install ? "openFail" : "failed"; }
            try
            {
                plan = await Task.Run(() => new UpdatePlan(Root,feed.Cached(),feed));
                if (message == "updated" && plan.Installed[id] != item.Version) message = "canceled";
                if (message == "ready" && !plan.Ready.Contains(id)) message = "invalid";
            }
            catch (Exception) { plan = new UpdatePlan(Root,null,null); message = "invalid"; }
            busy = false;
            Draw(message);
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
            {
                timer.Dispose();
                icon.Visible = false;
                icon.Dispose();
                menu.Dispose();
                form.CanExit = true;
                form.Dispose();
                normal.Dispose();
                news.Dispose();
            }
            base.Dispose(disposing);
        }
    }
}
