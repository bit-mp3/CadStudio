using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Web.Script.Serialization;

namespace CadStudio
{
    internal sealed class UpdatePlan
    {
        internal static readonly string[] Ids = { "core", "sheets", "ventilation", "areas", "languages" };
        internal readonly Dictionary<string, string> Installed = new Dictionary<string, string>();
        internal readonly Dictionary<string, FeedPackage> Offers = new Dictionary<string, FeedPackage>();
        internal readonly HashSet<string> Ready = new HashSet<string>();
        internal readonly FeedManifest Manifest;
        internal readonly bool Broken;
        internal bool Full { get { return Offers.ContainsKey("core"); } }

        internal UpdatePlan(string bundle, FeedManifest manifest, UpdateFeed feed)
        {
            Manifest = manifest;
            foreach (string id in Ids)
            {
                string path = id == "core" ? Path.Combine(bundle, "CadStudio.version")
                    : Path.Combine(bundle, "Contents", "modules", id + ".version");
                Installed[id] = ReadMarker(path);
                if (Installed[id] == null) Broken = true;
            }
            if (Broken || manifest == null) return;
            int core = new Version(manifest.Core).CompareTo(new Version(Installed["core"]));
            if (core < 0) return;
            if (core > 0 && manifest.Packages.Any(p => new Version(p.Version) < new Version(Installed[p.Id])))
            {
                Broken = true;
                return;
            }
            foreach (FeedPackage package in manifest.Packages)
            {
                if ((core > 0) != (package.Id == "core")) continue;
                if (new Version(package.Version) <= new Version(Installed[package.Id])) continue;
                Offers.Add(package.Id, package);
                if (feed == null) continue;
                using (var verified = feed.OpenVerified(manifest, package))
                    if (verified != null) Ready.Add(package.Id);
            }
        }

        private static string ReadMarker(string path)
        {
            try
            {
                if (new FileInfo(path).Length > 17) return null;
                string value = File.ReadAllText(path);
                Version v;
                if (Version.TryParse(value, out v) && v.Build >= 0 && v.Revision < 0 &&
                    v.Major <= 65535 && v.Minor <= 65535 && v.Build <= 65535 && v.ToString() == value)
                    return value;
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
            return null;
        }
    }

    internal sealed class Preferences
    {
        public bool Automatic { get; set; }
        public long Success { get; set; }
        public long Attempt { get; set; }
        public string Notified { get; set; }

        public Preferences() { Automatic = true; }

        internal bool Due(DateTime now)
        {
            long elapsed = now.Ticks - Attempt;
            return Automatic && (elapsed < 0 || elapsed >= TimeSpan.FromDays(1).Ticks);
        }

        internal string LastCheck()
        {
            return Success > 0 && Success <= DateTime.MaxValue.Ticks
                ? new DateTime(Success, DateTimeKind.Utc).ToLocalTime().ToString("dd.MM.yyyy  HH:mm") : "";
        }

        private static string FileName(string dir) { return Path.Combine(dir, "preferences.json"); }
        internal static Preferences Load(string dir)
        {
            try
            {
                string path = FileName(dir);
                if (new FileInfo(path).Length <= 4096)
                {
                    var json = File.ReadAllText(path);
                    var parser = new JavaScriptSerializer { MaxJsonLength = 4096, RecursionLimit = 3 };
                    // TypeConverter can also throw a base Exception for a damaged number.
                    try { return parser.Deserialize<Preferences>(json) ?? new Preferences(); }
                    catch (Exception) { return new Preferences(); }
                }
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
            return new Preferences();
        }

        internal bool Save(string dir)
        {
            string dest = FileName(dir);
            string temp = dest + "." + Guid.NewGuid().ToString("N");
            try
            {
                Directory.CreateDirectory(dir);
                File.WriteAllText(temp, new JavaScriptSerializer().Serialize(this));
                if (File.Exists(dest)) File.Replace(temp, dest, null);
                else File.Move(temp, dest);
                return true;
            }
            catch (IOException) { return false; }
            catch (UnauthorizedAccessException) { return false; }
        }
    }
}
