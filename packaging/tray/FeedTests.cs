// Compile only this file with UpdateFeed.cs and /define:FEED_TESTS.
// The production build uses ManifestTrust.cs and a pinned RSA public key.
#if FEED_TESTS
using System;
using System.IO;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;

namespace CadStudio
{
    internal static class ManifestTrust
    {
        // A deterministic test double, never linked into the tray application.
        internal static byte[] TestSignature(byte[] input)
        {
            var bytes = new byte[384];
            using (var hash = SHA256.Create()) hash.ComputeHash(input).CopyTo(bytes, 0);
            return bytes;
        }

        internal static bool Verify(byte[] input, byte[] signature)
        {
            return Convert.ToBase64String(TestSignature(input)) == Convert.ToBase64String(signature);
        }
    }

    internal static class FeedTests
    {
        private static readonly byte[] Body = Encoding.ASCII.GetBytes("Verified package bytes");
        private static readonly string[] Ids = { "core", "sheets", "ventilation", "areas", "languages" };
        private static int checkedCount;

        private static void Expect(bool result, string title)
        {
            if (!result) throw new Exception("Test failed: " + title);
            checkedCount++;
        }

        private static void Reject(Action action)
        {
            try { action(); }
            catch (InvalidDataException) { checkedCount++; return; }
            throw new Exception("Unexpected acceptance in check " + checkedCount);
        }

        private static object Call(UpdateFeed feed, string method, params object[] args)
        {
            var flags = BindingFlags.NonPublic | (feed == null ? BindingFlags.Static : BindingFlags.Instance);
            try { return typeof(UpdateFeed).GetMethod(method, flags).Invoke(feed, args); }
            catch (TargetInvocationException error) { throw error.InnerException; }
        }

        private static string Digest(byte[] bytes)
        {
            using (var sha = SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
        }

        private static string Fixture(string release)
        {
            var rows = new string[Ids.Length];
            for (int i = 0; i != rows.Length; i++)
            {
                rows[i] = "{\"id\":\"" + Ids[i] + "\",\"version\":\"1.7.0\",\"bytes\":" +
                    Body.Length + ",\"sha256\":\"" + Digest(Body) + "\"}";
            }
            return "{\"schema\":1,\"release\":\"" + release +
                "\",\"core\":\"1.7.0\",\"packages\":[" + string.Join(",", rows) + "]}";
        }

        private static FeedManifest Save(UpdateFeed feed, string text)
        {
            byte[] data = Encoding.UTF8.GetBytes(text);
            return (FeedManifest)Call(feed, "SaveManifest", data, ManifestTrust.TestSignature(data));
        }

        private static void TestShape(UpdateFeed feed)
        {
            Expect(feed.Cached() == null, "empty cache");
            string text = Fixture("1.7.0");
            foreach (string value in new[] {
                text.Replace("\"sheets\"", "\"core\""), text.Replace("\"sheets\"", "\"../me\""),
                text.Replace("\"1.7.0\"", "\"1.7.0.0\""), text.Replace("\"1.7.0\"", "\"65536.0.1\""),
                text.Replace("\"schema\":1", "\"schema\":2"), text.Replace("\"schema\":1", "\"schema\":\"1\""),
                text.Replace("\"schema\":1", "\"schema\":1,\"schema\":1"),
                text.Replace("\"schema\":1", "\"schema\":1,\"url\":\"https://example.com\""),
                text.Replace("\"version\":\"1.7.0\"", "\"version\":\"1.7.2\""),
                text.Replace("\"core\":\"1.7.0\"", "\"core\":\"1.6.1\""),
                text.Replace("\"bytes\":" + Body.Length, "\"bytes\":-1"),
                text.Replace("\"bytes\":" + Body.Length, "\"bytes\":67108865"),
                text.Replace("\"bytes\":" + Body.Length, "\"bytes\":0"),
                text.Replace("\"bytes\":" + Body.Length, "\"bytes\":\"200\""),
                text.Replace("\"bytes\":" + Body.Length, "\"bytes\":1.1"),
                text.Replace(Digest(Body), Digest(Body).ToUpperInvariant()),
                text.Replace(Digest(Body), "00"), Fixture("v1.7.1"), Fixture("1.7.00"),
                "{}", "[]", "not-json", "{", text + text, new string('X', 16385)
            }) Reject(() => Save(feed, value));
            var realData = Encoding.UTF8.GetBytes(text);
            Reject(() => Call(feed, "SaveManifest", realData, new byte[384]));
            Reject(() => Call(feed, "SaveManifest", realData, new byte[385]));
            Reject(() => Call(null, "ReadBounded", new MemoryStream(new byte[5]), 4));
            Expect(feed.Cached() == null, "invalid catalogs not persisted");
        }

        private static void TestOffline(string dir)
        {
            var feed = new UpdateFeed(dir);
            var first = Save(feed, Fixture("1.7.0"));
            var item = first.Packages[1];
            Expect(feed.Cached().Core == "1.7.0", "read saved catalog");
            Expect(feed.OpenVerified(first, item) == null, "missing package");

            long received = 0;
            Action<long> progress = n => received = n;
            Call(feed, "SavePackage", item, new MemoryStream(Body), progress);
            var bad = (byte[])Body.Clone();
            bad[0] ^= 16;
            Expect(received == Body.Length, "progress");
            Reject(() => Call(feed, "SavePackage", item, new MemoryStream(bad), null));
            Reject(() => Call(feed, "SavePackage", item, new MemoryStream(new byte[1]), null));
            Reject(() => Call(feed, "SavePackage", item, new MemoryStream(new byte[Body.Length+1]), null));

            var next = Save(feed, Fixture("1.7.1"));
            Reject(() => Save(feed, Fixture("1.7.0")));
            Reject(() => Save(feed, Fixture("1.7.1").Replace(Digest(Body), Digest(bad))));
            Reject(() => Save(feed, Fixture("1.7.2").Replace("\"version\":\"1.7.0\"", "\"version\":\"1.6.0\"")
                .Replace("\"core\":\"1.7.0\"", "\"core\":\"1.6.0\"")));

            var offline = new UpdateFeed(dir);
            string file;
            using (var stream = offline.OpenVerified(next, item))
            {
                Expect(stream != null && stream.Position == 0, "offline reuse");
                file = stream.Name;
                bool blocked = false;
                try { using (File.Open(file, FileMode.Open, FileAccess.Write)) { } }
                catch (IOException) { blocked = true; }
                Expect(blocked, "cannot modify while preparing launch");
            }
            Expect(offline.Download(first, item, null) == file, "no HTTP for an identical package");
            item.Id = "../bad";
            Expect(offline.OpenVerified(first,item) == null, "ignore forged package path");
            item.Id = "sheets";
            File.WriteAllBytes(file, bad);
            Expect(offline.OpenVerified(first,item) == null, "modified executable");
            item.Sha256 = Digest(bad);
            Expect(offline.OpenVerified(first,item) == null, "forged display metadata");
            Expect(Directory.GetFiles(dir, "*.part", SearchOption.AllDirectories).Length == 0, "no partial left");

            string cache = Path.Combine(dir, "CadStudio-updates.dat");
            byte[] content = File.ReadAllBytes(cache);
            byte[] entropy = Encoding.UTF8.GetBytes("CadStudio.UpdateFeed.1");
            byte[] payload = ProtectedData.Unprotect(content, entropy, DataProtectionScope.CurrentUser);
            payload[0] ^= 1;
            File.WriteAllBytes(cache, ProtectedData.Protect(payload, entropy, DataProtectionScope.CurrentUser));
            Expect(offline.Cached() == null, "valid DPAPI data with invalid publisher signature");
            content[content.Length-1] ^= 1;
            File.WriteAllBytes(cache, content);
            Expect(offline.Cached() == null, "damaged DPAPI cache");
            File.WriteAllBytes(cache, new byte[65537]);
            Expect(offline.Cached() == null, "oversize DPAPI cache");
        }

        private static void TestRedirects()
        {
            const string root = "https://github.com/bit-mp3/CadStudio/releases/";
            const string name = "CadStudio-updates.json";
            var start = new Uri(root + "latest/download/" + name);
            var tagged = new Uri(root + "download/v1.7.0/" + name);
            var asset = new Uri("https://release-assets.githubusercontent.com/github-production-release-asset/" +
                "1495613354/00000000-0000-0000-0000-000000000000?test=1");
            Expect((bool)Call(null, "SafeRedirect", start, tagged), "valid tag redirect");
            Expect((bool)Call(null, "SafeRedirect", tagged, asset), "valid CDN redirect");
            foreach (string value in new[] {
                tagged.ToString().Replace("https:", "http:"),
                tagged.ToString().Replace("github.com", "github.com.invalid"),
                tagged.ToString().Replace("github.com", "user@github.com"),
                tagged.ToString().Replace("bit-mp3", "other"),
                tagged.ToString().Replace("github.com", "github.com:8080"),
                tagged.ToString().Replace(name, "another.json"),
                asset.ToString().Replace("1495613354", "11"),
                asset.ToString().Replace("release-assets", "example")
            }) Expect(!(bool)Call(null, "SafeRedirect", start, new Uri(value)), "invalid redirect");
        }

        public static void Main(string[] args)
        {
            string dir = Path.Combine(Path.GetFullPath(args[0]), Guid.NewGuid().ToString("N"));
            TestShape(new UpdateFeed(dir));
            TestRedirects();
            TestOffline(dir);
            Console.WriteLine("Passed {0} feed checks.", checkedCount);

            // Optional health probe. Only a public checksum is fetched.
            if (args.Length > 1 && args[1] == "--github")
            {
                var uri = new Uri("https://github.com/bit-mp3/CadStudio/releases/latest/download/SHA256.txt");
                byte[] bytes = (byte[])Call(null, "GetBytes", uri, 2048);
                Expect(Encoding.ASCII.GetString(bytes).Contains("CadStudio-Setup-x64.exe"), "live checksum");
                Console.WriteLine("GitHub release redirect and checksum OK.");
            }
        }
    }
}
#endif
