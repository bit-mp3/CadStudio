// Exercise the packaged managed code without starting AutoCAD, Python or a WebView.
// Autodesk's desktop API and real drawing operations still require in-host testing.
using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;

internal static class CheckNative
{
    private const BindingFlags Static = BindingFlags.Static | BindingFlags.NonPublic;
    private const BindingFlags Instance = BindingFlags.Instance | BindingFlags.NonPublic;

    private static void Require(bool valid, string message)
    {
        if (!valid)
            throw new InvalidOperationException(message);
    }

    private static int Main(string[] args)
    {
        try
        {
            CheckBuild(Path.Combine(args[0], "Contents"), int.Parse(args[1]));
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine(error);
            return 1;
        }
    }

    private static void CheckBuild(string contents, int year)
    {
        string folder = year == 2027 ? contents : Path.Combine(contents, year.ToString());
        var dll = Assembly.LoadFrom(Path.Combine(folder, "CadStudio.Palette.dll"));
        Require(dll.GetName().Version!.ToString(3) == "1.7.0", "Unexpected plugin version");
        string api = new[] { "20.0", "20.1", "21.0", "22.0", "23.0", "23.1", "24.0", "24.1",
                             "24.2", "24.3", "25.0", "25.1", "26.0" }[year - 2015];
        foreach (var name in new[] { "AcMgd", "AcDbMgd", "AcCoreMgd" })
        {
            var reference = dll.GetReferencedAssemblies().Single(a =>
                name.Equals(a.Name, StringComparison.OrdinalIgnoreCase));
            Require(reference.Version!.ToString(2) == api, $"Wrong {name} reference for {year}");
        }
        foreach (var part in new[] { "Core", "Wpf" })
        {
            string name = "Microsoft.Web.WebView2." + part;
            var dep = Assembly.LoadFrom(Path.Combine(folder, name + ".dll"));
            Require(dll.GetReferencedAssemblies().Single(a => a.Name == name).FullName == dep.FullName,
                "WebView2 assembly identity does not match");
        }
        var launch = dll.GetType("CadStudio.ServerLauncher", true)!.GetMethod("Prepare", Static)!;
        var start = (ProcessStartInfo)launch.Invoke(null, new object[] { folder })!;
        string script = Path.Combine(contents, "app", "server.py");
        using var owner = Process.GetCurrentProcess();
        string pid = owner.Id.ToString();
        Require(start.FileName == Path.Combine(contents, "runtime", "pythonw.exe") &&
            start.WorkingDirectory == Path.GetDirectoryName(script) &&
            !start.UseShellExecute && start.CreateNoWindow, "Incorrect runtime location or launch mode");
#if NETFRAMEWORK
        Require(start.Arguments == $"-B \"{script}\" --port 8766 --owner-pid {pid}", "Bad Python arguments");
#else
        Require(start.ArgumentList.SequenceEqual(new[] { "-B", script, "--port", "8766", "--owner-pid", pid }),
            "Bad Python arguments");
#endif
        var panel = dll.GetType("CadStudio.SheetPanel", true)!;
        CheckOwner(dll, panel, pid);
        CheckRoutes(dll, panel);
        CheckLanguages(dll);
        Console.WriteLine($"PASS AutoCAD {year} API {api}, CLR {Environment.Version}, launch, ownership, routes, 11 languages");
    }

    private static void CheckLanguages(Assembly dll)
    {
        var type = dll.GetType("CadStudio.NativeLanguage", true)!;
        var parse = type.GetMethod("Parse", Static)!;
        var lookup = type.GetMethod("Text", Instance)!;
        string Text(string json, string source) =>
            (string)lookup.Invoke(parse.Invoke(null, new object[] { json }), new object[] { source })!;
        foreach (var bad in new[] { "", "{", "[]", "null", "{\"language\":true}", "{\"language\":[]}",
            "{\"language\":\"unknown\"}", "{\"language\":\"en\"}" + new string(' ', 1024) })
            Require(Text(bad, "Чертежи") == "Чертежи", "Language fallback");
        var languages = new[] { "ru", "en", "de", "es", "fr", "pt", "zh", "hi", "ar", "bn", "ur" };
        var labels = new[] { "Чертежи", "Drawings", "Zeichnungen", "Dibujos", "Dessins", "Desenhos",
            "图纸", "ड्रॉइंग", "الرسومات", "ড্রয়িং", "ڈرائنگز" };
        for (int i = 0; i < languages.Length; i++)
        {
            string json = "{\"language\":\"" + languages[i] + "\"}";
            var rtl = type.GetProperty("RightToLeft", Instance)!;
            Require((bool)rtl.GetValue(parse.Invoke(null, new object[] { json }))! == (languages[i] is "ar" or "ur"),
                "Text direction " + languages[i]);
            Require(Text(json, "Чертежи") == labels[i], "Invalid language column " + languages[i]);
            Require(Text(json, "CADSTUDIOFRAMES") == "CADSTUDIOFRAMES", "Command name changed");
            foreach (var source in new[] { "Штампы", "Проверка трасс", "Листы и штампы", "Повторить", "Вентиляция" })
            {
                string value = Text(json, source);
                Require(value.Length > 0 && (i == 0) == (value == source), "Invalid translation " + languages[i]);
            }
        }
    }

    private static void CheckOwner(Assembly dll, Type panel, string pid)
    {
        var check = panel.GetMethod("CheckEditor", Static)!;
        bool Verify(string data, bool packaged = true)
        {
#if NETFRAMEWORK
            var parse = dll.GetType("CadStudio.JsonSerializer", true)!.GetMethod("Parse", Static)!;
            object root = parse.Invoke(null, new object[] { data })!;
#else
            using var json = System.Text.Json.JsonDocument.Parse(data);
            object root = json.RootElement;
#endif
            return (bool)check.Invoke(null, new[] { root, packaged })!;
        }
        const string prefix = "{\"app\":\"sheet-studio\",\"version\":\"1.7.0\",\"ownerPid\":";
        const string basic = "{\"app\":\"sheet-studio\"}";
        string current = prefix + pid + "}";
        Require(Verify(current) && !Verify("{}") && Verify(basic, false), "Editor compatibility check");
        foreach (var bad in new[] { basic, current.Replace("1.7.0", "1.6.0"), current.Replace("ownerPid", "other"),
                                    prefix + "1}", prefix + "null}", prefix + "\"" + pid + "\"}" })
        {
            try
            {
                Verify(bad);
                throw new InvalidOperationException("The palette did not report an incompatible editor");
            }
            catch (TargetInvocationException e) when (e.InnerException?.GetType().Name == "EditorMismatchException")
            {
                Require(!string.IsNullOrWhiteSpace(e.InnerException.Message), "Missing retry message");
            }
        }
    }

    private static void CheckRoutes(Assembly dll, Type panel)
    {
        var dialog = dll.GetType("CadStudio.ToolDialog", true)!;
        var presentation = dialog.GetMethod("Presentation", Static)!;
        var companion = dialog.GetMethod("IsCompanion", Static)!;
        var page = panel.GetMethod("PageFor", Instance)!;
        var valid = panel.GetMethod("IsLocalPage", Static)!;
        // Only exercise routing. The constructor would create a real WPF control.
#if NETFRAMEWORK
        var view = System.Runtime.Serialization.FormatterServices.GetUninitializedObject(panel);
#else
        var view = System.Runtime.CompilerServices.RuntimeHelpers.GetUninitializedObject(panel);
#endif
        string Route(string key) => ((Uri)page.Invoke(view, new object[] { key })!).AbsoluteUri;
        bool Allowed(string url) => (bool)valid.Invoke(null, new object[] { url })!;
        const string origin = "http://127.0.0.1:8766/";
        Require(Route("") == origin + "?compact=1&host=1&utilityHost=1", "Invalid palette URL");
        panel.GetField("_dialog", Instance)!.SetValue(view, true);
        foreach (var key in new[] { "room", "check", "balance", "size", "route", "node", "label", "frames", "stamp", "book" })
        {
            const string app = "?compact=1&host=1&dialog=1&view=";
            var expected = key switch
            {
                "frames" or "book" => app + key,
                "stamp" => app + "frames&tab=stamp",
                _ => "utility?host=1&tool=" + key
            };
            var config = presentation.Invoke(null, new object[] { key });
            Require(config != null &&
                Route(key) == origin + expected && Allowed(Route(key)), "Invalid dialog route " + key);
            Require((bool)companion.Invoke(null, new object[] { key })! == (key is "room" or "check"),
                "Incorrect companion window " + key);
            if (key == "check")
            {
                var type = config!.GetType();
                Require((string)type.GetProperty("Title")!.GetValue(config)! == "Проверка трасс" &&
                    (double)type.GetProperty("Width")!.GetValue(config)! == 560 &&
                    (double)type.GetProperty("Height")!.GetValue(config)! == 760, "Invalid check window");
            }
        }
        Require(!Allowed("http://127.0.0.1:8765/") && !Allowed(origin + "utility?host=1&tool=bad"),
            "Unexpected WebView route");
    }
}
