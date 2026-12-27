// Compile with the trusted staged WebView2 libraries via check-webview.py.
// The form never appears on the desktop, even on a failed assertion.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

internal sealed class WebViewCheck
{
    readonly JavaScriptSerializer json = new JavaScriptSerializer();
    readonly List<string> messages = new List<string>();
    CoreWebView2 core;
    string origin, dialog;
    int requests;

    [STAThread]
    static int Main(string[] args)
    {
        Uri address;
        if (args.Length != 3 || !Uri.TryCreate(args[0], UriKind.Absolute, out address)
            || address.Scheme != "http" || address.Host != "127.0.0.1" || address.UserInfo.Length != 0
            || args[0] != address.GetLeftPart(UriPartial.Authority)
            || (args[2] != "acad" && args[2] != "nano"))
            return 2;

        bool passed = false;
        var test = new WebViewCheck { origin = args[0] };
        using (var context = new ApplicationContext())
        using (var host = new Form { Width = 1190, Height = 860, ShowInTaskbar = false, Visible = false })
        using (var timer = new Timer { Interval = 10 })
        {
            var web = new WebView2 { Dock = DockStyle.Fill };
            web.CreationProperties = new CoreWebView2CreationProperties { UserDataFolder = args[1] };
            host.Controls.Add(web);
            // Real native handles and message pump, without Form.Show().
            var unused = host.Handle;
            unused = web.Handle;
            timer.Tick += async delegate {
                timer.Stop();
                try
                {
                    if (host.Visible) throw new Exception("Test form must stay hidden.");
                    await web.EnsureCoreWebView2Async();
                    await test.Check(web.CoreWebView2, args[2] == "nano");
                    if (host.Visible) throw new Exception("Window unexpectedly became visible.");
                    passed = true;
                }
                catch (Exception e) { Console.Error.WriteLine("FAIL " + e.Message); }
                finally { web.Dispose(); context.ExitThread(); }
            };
            timer.Start();
            Application.Run(context);
        }
        return passed ? 0 : 1;
    }

    void Receive(object sender, CoreWebView2WebMessageReceivedEventArgs args)
    {
        if (!args.Source.StartsWith(origin + "/", StringComparison.Ordinal)) return;
        var data = json.Deserialize<Dictionary<string, object>>(args.WebMessageAsJson);
        object action, id, name;
        if (!data.TryGetValue("action", out action)) return;
        if (data.TryGetValue("tool", out name)) action += "/" + name;
        if (data.TryGetValue("request", out id)) action += "/" + id;
        messages.Add((string)action);
    }

    void NoDialog()
    {
        if (dialog != null) throw new Exception("Unexpected script dialog: " + dialog);
    }

    async Task Wait(string test)
    {
        var clock = Stopwatch.StartNew();
        while (clock.ElapsedMilliseconds < 10000)
        {
            NoDialog();
            if (await core.ExecuteScriptAsync("(()=>{try{return !!(" + test + ")}catch(e){return false}})()") == "true")
                return;
            await Task.Delay(80);
        }
        throw new Exception("Expected " + test + " at " + core.Source.Split('?')[0]);
    }

    async Task Run(string script)
    {
        string reply = await core.ExecuteScriptAsync(
            "(()=>{try{" + script + ";return true}catch(e){return e.name+' '+e.message}})()");
        if (reply != "true") throw new Exception("UI action failed: " + reply);
    }

    async Task Signal(string name)
    {
        for (int attempt = 0; attempt < 100; ++attempt)
        {
            NoDialog();
            if (messages.Contains(name)) return;
            await Task.Delay(90);
        }
        throw new Exception("Expected " + name + ", got " + string.Join(", ", messages));
    }

    async Task Navigate(string route, string condition, bool bridge = true)
    {
        var finished = new TaskCompletionSource<bool>();
        EventHandler<CoreWebView2NavigationCompletedEventArgs> callback =
            (s, e) => finished.TrySetResult(e.IsSuccess);
        messages.Clear();
        core.NavigationCompleted += callback;
        try
        {
            core.Navigate(origin + route);
            if (await Task.WhenAny(finished.Task, Task.Delay(15000)) != finished.Task || !await finished.Task)
                throw new Exception("Failed navigation: " + route);
        }
        finally { core.NavigationCompleted -= callback; }
        await Wait(condition);
        if (bridge) await Signal("tool-bridge-ready");
    }

    async Task Close(bool allowed)
    {
        int id = ++requests;
        core.PostWebMessageAsJson(json.Serialize(new { action = "prepare-tool-change", request = id }));
        await Signal((allowed ? "tool-change-ready/" : "tool-change-blocked/") + id);
    }

    async Task Check(CoreWebView2 web, bool nano)
    {
        core = web;
        core.Settings.IsWebMessageEnabled = true;
        core.Settings.AreDefaultContextMenusEnabled = false;
        core.Settings.AreDevToolsEnabled = false;
        core.Settings.AreHostObjectsAllowed = false;
        core.Settings.AreDefaultScriptDialogsEnabled = false;
        core.ScriptDialogOpening += (s, e) => { dialog = e.Kind.ToString(); };
        core.PermissionRequested += (s, e) => e.State = CoreWebView2PermissionState.Deny;
        core.NavigationStarting += (s, e) => e.Cancel = !e.Uri.StartsWith(origin + "/", StringComparison.Ordinal);
        core.NewWindowRequested += (s, e) => e.Handled = true;
        core.WebMessageReceived += Receive;
        // A hidden Chromium renderer defers the native HTML dialog close event
        // until its next paint. Emulate page focus without focusing a Windows HWND.
        await core.CallDevToolsProtocolMethodAsync("Emulation.setFocusEmulationEnabled", "{\"enabled\":true}");
        Console.WriteLine("Hidden WebView2 " + core.Environment.BrowserVersionString + (nano ? " nano" : " acad"));
        const string root = "/?compact=1&host=1";
        const string tool = "/utility?host=1&tool=";
        const string model = "document.querySelector(\"#compact-groups [data-key='duct:model']\")";
        await Navigate(root + "&utilityHost=1", model, false);
        await Run(model + ".click()");
        await Wait("document.querySelector(\"#compact-favorites [data-key='duct:model']\")");
        await Run(model + ".previousElementSibling.click()");
        await Signal("open-tool/model");
        Console.WriteLine("PASS favorite and palette open-tool/model");

        await Navigate(root + "&dialog=1&view=frames&tab=stamp", "document.querySelector('#hs-toggle')");
        await Run("document.querySelector('#hs-toggle').click()");
        await Wait("!document.querySelector('#hs-all').disabled");
        await Run("document.querySelector('#hs-all').click(); document.querySelector('#hs-apply').click()");
        await Wait("document.querySelectorAll('#hs-review table').length===3");
        await Run("document.querySelector('#hs-back').click()");
        await Close(true);
        Console.WriteLine("PASS three-sheet stamp preview and native close");

        await Navigate(root + "&dialog=1&view=release", "document.querySelectorAll('#rel-rows tr').length===3");
        await Close(true);
        Console.WriteLine("PASS issue list and native close");

        await Navigate(tool + "balance", "!document.querySelector('#bal-area').disabled");
        await Wait("document.querySelector('#bal-file').textContent.includes('.dwg')");
        await Run("let f=document.querySelector('#bal-area'); f.value='38,75';"
            + "f.dispatchEvent(new Event('input',{bubbles:true}))");
        await Close(true);
        await Navigate(tool + "balance", "document.querySelector('#bal-area').value==='38,75'");
        Console.WriteLine("PASS immediate close before debounce, restored 38.75");

        await Navigate(tool + "model",
            "document.querySelector('#md-try')?.getClientRects().length&&window.networkCanClose()===true");
        await Run("document.querySelector('#md-try').click()");
        await Wait("document.querySelector('#md-preview').open");
        await Close(false);
        await Run("document.querySelector('#md-preview [data-confirm]').click()");
        await Wait("document.querySelectorAll('#md-map [data-route]').length===26&&window.networkCanClose()===true");
        await Close(true);
        Console.WriteLine("PASS model close blocked during preview, allowed after commit");

        foreach (string name in new[] { "water", "drain", "network", "heat" })
        {
            await Navigate(tool + name, "document.querySelector('#net-model-add')&&!document.querySelector('#net-model-add').disabled");
            if (nano && name == "water")
            {
                await Run("document.querySelector('.nano-pick button').click()");
                await Wait("document.querySelector('.nano-clear')&&!document.querySelector('.nano-clear').hidden");
                await Run("document.querySelector('#net-capture').click()");
                await Wait("!document.querySelector('#net-insert').disabled");
            }
            await Close(true);
            Console.WriteLine("PASS " + name + " ready and close");
        }
    }
}
