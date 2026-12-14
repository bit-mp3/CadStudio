// Run from packaging/tray with the .NET Framework 4.8 csc.exe:
// csc /nologo /target:exe /define:RELEASE_TESTS /platform:x64 /codepage:65001 /r:System.Net.Http.dll /r:System.Security.dll /r:System.Runtime.Serialization.dll /resource:PublisherKey.xml,PublisherKey.xml /out:ReleaseTests.exe UpdateFeed.cs ManifestTrust.cs ReleaseTests.cs
// ReleaseTests.exe --local <release-directory> <test-root>
// ReleaseTests.exe --github <test-root>
// Each run creates a fresh cache. No executable from the release is ever started.
#if RELEASE_TESTS
using System;
using System.IO;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;

namespace CadStudio
{
    internal static class ReleaseTests
    {
        private const string ExpectedVersion = "1.8.0";
        private static readonly string[] Ids = { "core", "sheets", "ventilation", "areas", "languages" };

        private static void Require(bool ok, string detail)
        {
            if (!ok) throw new InvalidDataException(detail);
        }

        private static string AssetName(string id)
        {
            return id == "core" ? "CadStudio-Setup-x64.exe" : "CadStudio-Update-" + id + "-x64.exe";
        }

        private static void CheckCatalog(FeedManifest manifest)
        {
            Require(manifest != null && manifest.Release == ExpectedVersion &&
                manifest.Core == ExpectedVersion && manifest.Packages.Length == Ids.Length,
                "Expected release and core " + ExpectedVersion + " with five packages.");
            for (int i = 0; i < Ids.Length; ++i)
            {
                FeedPackage package = manifest.Packages[i];
                Require(package.Id == Ids[i] && package.Version == ExpectedVersion,
                    "Unexpected package or version for " + Ids[i]);
            }
        }

        private static void CheckFile(FileStream stream, FeedPackage package)
        {
            Require(stream != null && stream.Position == 0 &&
                Path.GetFileName(stream.Name) == AssetName(package.Id) && stream.Length == package.Bytes,
                "Missing, incorrectly named or incorrectly sized asset for " + package.Id);
            using (var sha = SHA256.Create())
            {
                string hash = BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
                Require(hash == package.Sha256, "SHA-256 mismatch for " + package.Id);
            }
        }

        private static FeedManifest Local(UpdateFeed feed, string source)
        {
            byte[] data = File.ReadAllBytes(Path.Combine(source, "CadStudio-updates.json"));
            byte[] signature = File.ReadAllBytes(Path.Combine(source, "CadStudio-updates.sig"));
            Require(ManifestTrust.Verify(data, signature), "Invalid release signature.");
            var changed = (byte[])data.Clone();
            changed[changed.Length / 2] ^= 1;
            Require(!ManifestTrust.Verify(changed, signature), "Changed catalog accepted.");
            var forged = (byte[])signature.Clone();
            forged[0] ^= 1;
            Require(!ManifestTrust.Verify(data, forged), "Changed signature accepted.");

            // Exercise the same parser and DPAPI cache writer as Check(), without HTTP.
            MethodInfo save = typeof(UpdateFeed).GetMethod("SaveManifest",
                BindingFlags.NonPublic | BindingFlags.Instance);
            var result = (FeedManifest)save.Invoke(feed, new object[] { data, signature });
            CheckCatalog(result);
            Console.WriteLine("Publisher signature, tamper rejection and catalog OK.");
            foreach (var package in result.Packages)
            {
                string path = Path.Combine(source, AssetName(package.Id));
                using (var file = File.OpenRead(path)) CheckFile(file, package);
                Console.WriteLine("Local {0} {1}: {2} bytes, SHA-256 OK.", package.Id, package.Version, package.Bytes);
            }
            return result;
        }

        private static T Retry<T>(string operation, Func<T> request)
        {
            for (int attempt = 1; ; ++attempt)
            {
                try { return request(); }
                catch (WebException) { if (attempt >= 3) throw; }
                catch (IOException) { if (attempt >= 3) throw; }
                Console.WriteLine("Retrying {0} ({1}/3).", operation, attempt + 1);
                Thread.Sleep(1500 * attempt);
            }
        }

        private static FeedManifest GitHub(UpdateFeed feed)
        {
            FeedManifest manifest = Retry("release check", feed.Check);
            CheckCatalog(manifest);
            foreach (var package in manifest.Packages)
            {
                long progress = 0;
                string path = Retry(package.Id, () => feed.Download(manifest, package, n => progress = n));
                Require(progress == package.Bytes, "Incomplete download for " + package.Id);
                using (var file = File.OpenRead(path)) CheckFile(file, package);
                Console.WriteLine("GitHub {0} {1}: {2} bytes, SHA-256 OK.", package.Id, package.Version, package.Bytes);
            }
            return manifest;
        }

        private static void Offline(string cache, FeedManifest original, bool downloaded)
        {
            var offline = new UpdateFeed(cache);
            FeedManifest saved = offline.Cached();
            CheckCatalog(saved);
            for (int i = 0; i < Ids.Length; i++)
            {
                FeedPackage item = saved.Packages[i];
                Require(item.Sha256 == original.Packages[i].Sha256 && item.Bytes == original.Packages[i].Bytes,
                    "Unexpected cache contents for " + item.Id);
                if (downloaded)
                    using (var stream = offline.OpenVerified(saved, item)) CheckFile(stream, item);
            }
            Require(Directory.GetFiles(cache, "*.part", SearchOption.AllDirectories).Length == 0,
                "Temporary partial download left behind.");
            Console.WriteLine(downloaded ? "Offline catalog and five cached packages OK." : "Offline catalog OK.");
        }

        public static int Main(string[] args)
        {
            bool network = args.Length == 2 && args[0] == "--github";
            if (!network && !(args.Length == 3 && args[0] == "--local"))
            {
                Console.Error.WriteLine("Use --local <release-directory> <test-root> or --github <test-root>.");
                return 2;
            }
            try
            {
                string root = Path.GetFullPath(args[args.Length - 1]);
                string cache = Path.Combine(root, "feed-" + Guid.NewGuid().ToString("N"));
                Require(!Directory.Exists(cache), "Cache must not already exist.");
                Directory.CreateDirectory(cache);
                Console.WriteLine("Test cache: {0}", cache);
                var feed = new UpdateFeed(cache);
                FeedManifest original = network ? GitHub(feed) : Local(feed, Path.GetFullPath(args[1]));
                Offline(cache, original, network);
                return 0;
            }
            catch (Exception error)
            {
                if (error is TargetInvocationException && error.InnerException != null) error = error.InnerException;
                Console.Error.WriteLine("Release verification failed ({0}): {1}", error.GetType().Name, error.Message);
                return 1;
            }
        }
    }
}
#endif
