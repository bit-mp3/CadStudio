using System;
using System.Diagnostics;
using System.IO;

namespace CadStudio;

internal static class ServerLauncher
{
    internal const string Port = "8766";
    internal static readonly string Version = typeof(ServerLauncher).Assembly.GetName().Version!.ToString(3);

    internal static int OwnerPid
    {
        get
        {
#if NETFRAMEWORK
            using var process = Process.GetCurrentProcess();
            return process.Id;
#else
            return Environment.ProcessId;
#endif
        }
    }

    private static string ContentsFolder(string installFolder)
    {
        // All the year-specific DLLs share Contents/app and Contents/runtime.
        if (int.TryParse(Path.GetFileName(installFolder), out int year) && year is >= 2015 and <= 2026)
            return Path.GetDirectoryName(installFolder)!;
        return installFolder;
    }

    internal static bool IsPackaged(string installFolder)
    {
        string folder = ContentsFolder(installFolder);
        // Only a developer build explicitly points to an external server script.
        return Directory.Exists(Path.Combine(folder, "app")) ||
            Directory.Exists(Path.Combine(folder, "runtime")) ||
            !File.Exists(Path.Combine(folder, "CadStudio.ServerPath.txt"));
    }

    internal static ProcessStartInfo Prepare(string installFolder)
    {
        bool packaged = IsPackaged(installFolder);
        installFolder = ContentsFolder(installFolder);
        string app = Path.Combine(installFolder, "app");
        string python = Path.Combine(installFolder, "runtime");
        string runtime = Path.Combine(python, "pythonw.exe");
        string script = Path.Combine(app, "server.py");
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
#if NETFRAMEWORK
        bool absolute = script.StartsWith(@"\\", StringComparison.Ordinal) ||
            (script.Length > 2 && script[1] == ':' && (script[2] == '\\' || script[2] == '/'));
#else
        bool absolute = Path.IsPathFullyQualified(script);
#endif
        if (!absolute || script.Contains("\"") || !File.Exists(script) || !File.Exists(runtime))
            throw new FileNotFoundException("Не найден редактор или его Python. Переустанови CadStudio.");

        var start = new ProcessStartInfo(runtime)
        {
            WorkingDirectory = Path.GetDirectoryName(script)!,
            UseShellExecute = false,
            CreateNoWindow = true,
            WindowStyle = ProcessWindowStyle.Hidden
        };
#if NETFRAMEWORK
        // A Windows file path cannot end in a slash or contain a quote.
        start.Arguments = "-B \"" + script + "\" --port " + Port;
        if (packaged)
            start.Arguments += " --owner-pid " + OwnerPid.ToString(System.Globalization.CultureInfo.InvariantCulture);
#else
        start.ArgumentList.Add("-B");
        start.ArgumentList.Add(script);
        start.ArgumentList.Add("--port");
        start.ArgumentList.Add(Port);
        if (packaged)
        {
            start.ArgumentList.Add("--owner-pid");
            start.ArgumentList.Add(OwnerPid.ToString(System.Globalization.CultureInfo.InvariantCulture));
        }
#endif
        return start;
    }
}
