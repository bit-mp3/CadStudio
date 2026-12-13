using System;
using System.Diagnostics;
using System.IO;

namespace CadStudio;

internal static class ServerLauncher
{
    internal const string Port = "8766";

    internal static ProcessStartInfo Prepare(string installFolder)
    {
        // The year-specific DLLs in Contents/2025 and Contents/2026 share Contents/app.
        if (Path.GetFileName(installFolder) is "2025" or "2026")
            installFolder = Path.GetDirectoryName(installFolder)!;
        string app = Path.Combine(installFolder, "app");
        string python = Path.Combine(installFolder, "runtime");
        string runtime = Path.Combine(python, "pythonw.exe");
        string script = Path.Combine(app, "server.py");
        bool packaged = Directory.Exists(app) || Directory.Exists(python);
        // A partial installation must never silently use the developer environment.
        if (!packaged)
        {
            string developmentPath = Path.Combine(installFolder, "CadStudio.ServerPath.txt");
            if (File.Exists(developmentPath))
            {
                script = File.ReadAllText(developmentPath).Trim();
                runtime = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "Programs", "Python", "Python313", "pythonw.exe");
            }
        }
        if (!Path.IsPathFullyQualified(script) || !File.Exists(script) || !File.Exists(runtime))
            throw new FileNotFoundException("Не найден редактор или его Python. Переустанови CadStudio.");

        var start = new ProcessStartInfo(runtime)
        {
            WorkingDirectory = Path.GetDirectoryName(script)!,
            UseShellExecute = false,
            CreateNoWindow = true,
            WindowStyle = ProcessWindowStyle.Hidden
        };
        start.ArgumentList.Add("-B");
        start.ArgumentList.Add(script);
        start.ArgumentList.Add("--port");
        start.ArgumentList.Add(Port);
        if (packaged)
        {
            start.ArgumentList.Add("--owner-pid");
            start.ArgumentList.Add(Environment.ProcessId.ToString(System.Globalization.CultureInfo.InvariantCulture));
        }
        return start;
    }
}
