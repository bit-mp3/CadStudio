// Release metadata is trusted only after RSA verification, including when offline.
// The UI compares this feed with the installed versions before offering an update.
using System;
using System.IO;
using System.Net;
using System.Net.Http;
using System.Runtime.Serialization.Json;
using System.Security.Authentication;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Xml;

namespace CadStudio
{
    internal sealed class FeedPackage
    {
        internal string Id;
        internal string Version;
        internal long Bytes;
        internal string Sha256;
    }

    internal sealed class FeedManifest
    {
        internal string Release;
        internal string Core;
        internal FeedPackage[] Packages;
    }

    internal sealed class UpdateFeed
    {
        private const string Root = "https://github.com/bit-mp3/CadStudio/releases/";
        private const string Latest = Root + "latest/download/CadStudio-updates.";
        private const string AssetRoot = "/github-production-release-asset/1495613354/";
        private const int ManifestLimit = 16384;
        private const int SignatureBytes = 384;
        private const int CacheLimit = 64 * 1024;
        private const string Component = @"(?:0|[1-9][0-9]{0,4})";
        private const string Number = Component + @"\." + Component + @"\." + Component;
        private static readonly string[] Ids = { "core", "sheets", "ventilation", "areas", "languages" };
        private static readonly byte[] Entropy = Encoding.UTF8.GetBytes("CadStudio.UpdateFeed.1");
        private readonly string directory;
        private readonly string cache;
        private readonly object gate = new object();

        internal UpdateFeed(string directory)
        {
            this.directory = Path.GetFullPath(directory);
            cache = Path.Combine(this.directory, "CadStudio-updates.dat");
        }

        internal FeedManifest Check()
        {
            return SaveManifest(GetBytes(new Uri(Latest + "json"), ManifestLimit),
                                GetBytes(new Uri(Latest + "sig"), SignatureBytes));
        }

        private FeedManifest SaveManifest(byte[] manifest, byte[] signature)
        {
            FeedManifest next = Authenticate(manifest, signature);
            lock (gate)
            {
                FeedManifest prior = Cached();
                if (prior != null) RequireForward(prior, next);

                byte[] blob = new byte[signature.Length + manifest.Length];
                Buffer.BlockCopy(signature, 0, blob, 0, signature.Length);
                Buffer.BlockCopy(manifest, 0, blob, signature.Length, manifest.Length);
                byte[] protectedBlob = ProtectedData.Protect(blob, Entropy, DataProtectionScope.CurrentUser);
                if (protectedBlob.Length > CacheLimit) throw new InvalidDataException();
                Store(cache, stream => stream.Write(protectedBlob, 0, protectedBlob.Length));
                return next;
            }
        }

        internal FeedManifest Cached()
        {
            lock (gate)
            {
                try
                {
                    if (!Directory.Exists(directory) || IsLink(directory) ||
                        !File.Exists(cache) || IsLink(cache)) return null;
                    byte[] data;
                    using (var stream = File.OpenRead(cache))
                        data = ReadBounded(stream, CacheLimit);
                    byte[] blob = ProtectedData.Unprotect(data, Entropy, DataProtectionScope.CurrentUser);
                    if (blob.Length <= SignatureBytes || blob.Length > ManifestLimit + SignatureBytes) return null;
                    var signature = new byte[SignatureBytes];
                    var manifest = new byte[blob.Length - SignatureBytes];
                    Buffer.BlockCopy(blob, 0, signature, 0, signature.Length);
                    Buffer.BlockCopy(blob, signature.Length, manifest, 0, manifest.Length);
                    return Authenticate(manifest, signature);
                }
                catch (InvalidDataException) { return null; }
                catch (IOException) { return null; }
                catch (CryptographicException) { return null; }
                catch (UnauthorizedAccessException) { return null; }
            }
        }

        internal string Download(FeedManifest manifest, FeedPackage package, Action<long> receivedBytes)
        {
            string release;
            FeedPackage item = Resolve(manifest, package, out release);
            if (item == null) throw new InvalidDataException();
            using (var existing = OpenVerified(manifest, item))
            {
                if (existing != null)
                {
                    if (receivedBytes != null) receivedBytes(item.Bytes);
                    return existing.Name;
                }
            }

            var source = new Uri(Root + "download/v" + release + "/" + FileName(item));
            string path = PackagePath(item);
            Fetch(source, item.Bytes, input => SavePackage(item, input, receivedBytes));
            return path;
        }

        // Hold the returned stream until ShellExecute returns. FileShare.Read denies
        // changes to the executable between the last hash check and process creation.
        internal FileStream OpenVerified(FeedManifest manifest, FeedPackage package)
        {
            FileStream stream = null;
            try
            {
                string release;
                FeedPackage item = Resolve(manifest, package, out release);
                if (item == null) return null;
                string path = PackagePath(item);
                string folder = Path.GetDirectoryName(path);
                if (!Directory.Exists(folder) || IsLink(folder) ||
                    !File.Exists(path) || IsLink(path)) return null;
                stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
                if (!HashMatches(stream, item)) return null;
                stream.Position = 0;
                var verified = stream;
                stream = null;
                return verified;
            }
            catch (IOException) { return null; }
            catch (CryptographicException) { return null; }
            catch (UnauthorizedAccessException) { return null; }
            finally { if (stream != null) stream.Dispose(); }
        }

        private static FeedPackage Find(FeedManifest manifest, string id)
        {
            foreach (FeedPackage item in manifest.Packages)
                if (item.Id == id) return item;
            throw new InvalidDataException();
        }

        private FeedPackage Resolve(FeedManifest manifest, FeedPackage package, out string release)
        {
            // Callers supply display data. Re-read all security-relevant fields
            // from the authenticated catalog, not from mutable form objects.
            release = null;
            if (manifest == null || package == null || Array.IndexOf(Ids, package.Id) < 0) return null;
            FeedManifest signed = Cached();
            if (signed == null || manifest.Core != signed.Core) return null;
            FeedPackage item = Find(signed, package.Id);
            if (item.Version != package.Version || item.Sha256 != package.Sha256 || item.Bytes != package.Bytes)
                return null;
            release = signed.Release;
            return item;
        }

        private static void RequireForward(FeedManifest prior, FeedManifest next)
        {
            if (new Version(next.Release) < new Version(prior.Release)) throw new InvalidDataException();
            foreach (FeedPackage current in prior.Packages)
            {
                FeedPackage item = Find(next, current.Id);
                if (new Version(item.Version) < new Version(current.Version))
                    throw new InvalidDataException();
                if (next.Release == prior.Release &&
                    (item.Version != current.Version || item.Sha256 != current.Sha256 || item.Bytes != current.Bytes))
                    throw new InvalidDataException();
            }
        }

        private static string FileName(FeedPackage item)
        {
            return item.Id == "core" ? "CadStudio-Setup-x64.exe" : "CadStudio-Update-" + item.Id + "-x64.exe";
        }

        private string PackagePath(FeedPackage item)
        {
            return Path.Combine(directory, item.Sha256, FileName(item));
        }

        private static bool IsLink(string path)
        {
            return (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0;
        }

        private void Store(string path, Action<FileStream> write)
        {
            string folder = Path.GetDirectoryName(path);
            Directory.CreateDirectory(directory);
            if (IsLink(directory)) throw new InvalidDataException();
            Directory.CreateDirectory(folder);
            if (IsLink(folder)) throw new InvalidDataException();
            string partial = Path.Combine(folder, Guid.NewGuid().ToString("N") + ".part");
            bool created = false;
            try
            {
                using (var stream = new FileStream(partial, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.None))
                {
                    created = true;
                    write(stream);
                    stream.Flush(true);
                }
                if (File.Exists(path))
                {
                    if (IsLink(path)) throw new InvalidDataException();
                    File.Replace(partial, path, null);
                }
                else File.Move(partial, path);
                created = false;
            }
            finally
            {
                // A failed download never replaces the last known good file.
                if (created) File.Delete(partial);
            }
        }

        private static bool HashMatches(FileStream stream, FeedPackage package)
        {
            if (stream.Length != package.Bytes) return false;
            stream.Position = 0;
            using (var sha = SHA256.Create())
            {
                string hex = BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "");
                return string.Equals(hex, package.Sha256, StringComparison.OrdinalIgnoreCase);
            }
        }

        private void SavePackage(FeedPackage item, Stream input, Action<long> receivedBytes)
        {
            Store(PackagePath(item), output => {
                byte[] buffer = new byte[65536];
                long total = 0;
                int count;
                while ((count = input.Read(buffer, 0, buffer.Length)) != 0)
                {
                    total += count;
                    if (total > item.Bytes) throw new InvalidDataException();
                    output.Write(buffer, 0, count);
                    if (receivedBytes != null) receivedBytes(total);
                }
                if (total != item.Bytes || !HashMatches(output, item)) throw new InvalidDataException();
            });
        }

        private static byte[] ReadBounded(Stream stream, int limit)
        {
            using (var data = new MemoryStream())
            {
                byte[] buffer = new byte[4096];
                int n;
                while ((n = stream.Read(buffer, 0, buffer.Length)) > 0)
                {
                    if (data.Length + n > limit) throw new InvalidDataException();
                    data.Write(buffer, 0, n);
                }
                if (data.Length == 0) throw new InvalidDataException();
                return data.ToArray();
            }
        }

        private static XmlElement Field(XmlElement parent, string name, string kind)
        {
            XmlElement element = parent[name];
            if (element == null || element.GetAttribute("type") != kind || element.Attributes.Count != 1)
                throw new InvalidDataException();
            return element;
        }

        private static string ReleaseNumber(XmlElement parent, string field)
        {
            string value = Field(parent, field, "string").InnerText;
            if (!Regex.IsMatch(value, @"\A" + Number + @"\z", RegexOptions.CultureInvariant))
                throw new InvalidDataException();
            var version = new Version(value);
            if (version.Major > 65535 || version.Minor > 65535 || version.Build > 65535)
                throw new InvalidDataException();
            return value;
        }

        private static FeedManifest Authenticate(byte[] manifest, byte[] signature)
        {
            if (manifest.Length == 0 || manifest.Length > ManifestLimit || signature.Length != SignatureBytes ||
                !ManifestTrust.Verify(manifest, signature)) throw new InvalidDataException();

            // Bounded JSON reader; no type activation from data. Object member
            // counts and required field checks also reject duplicate keys.
            var quotas = new XmlDictionaryReaderQuotas {
                MaxDepth = 8, MaxArrayLength = 256, MaxStringContentLength = 256,
                MaxBytesPerRead = 4096, MaxNameTableCharCount = 1024
            };
            var doc = new XmlDocument { XmlResolver = null, PreserveWhitespace = true };
            try
            {
                using (var json = JsonReaderWriterFactory.CreateJsonReader(manifest, quotas))
                    doc.Load(json);
            }
            catch (XmlException ex) { throw new InvalidDataException("Invalid update catalog.", ex); }
            var root = doc.DocumentElement;
            if (root == null || root.GetAttribute("type") != "object" || root.Attributes.Count != 1 ||
                root.ChildNodes.Count != 4 || Field(root, "schema", "number").InnerText != "1")
                throw new InvalidDataException();
            var result = new FeedManifest {
                Release = ReleaseNumber(root, "release"), Core = ReleaseNumber(root, "core"),
                Packages = new FeedPackage[Ids.Length]
            };
            XmlElement array = Field(root, "packages", "array");
            if (array.ChildNodes.Count != Ids.Length) throw new InvalidDataException();
            foreach (XmlNode child in array.ChildNodes)
            {
                var node = child as XmlElement;
                if (node == null || node.Name != "item" || node.GetAttribute("type") != "object" ||
                    node.Attributes.Count != 1 || node.ChildNodes.Count != 4) throw new InvalidDataException();
                string id = Field(node, "id", "string").InnerText;
                int pos = Array.IndexOf(Ids, id);
                if (pos < 0 || result.Packages[pos] != null) throw new InvalidDataException();
                string version = ReleaseNumber(node, "version");
                string size = Field(node, "bytes", "number").InnerText;
                string hash = Field(node, "sha256", "string").InnerText;
                if (new Version(version) > new Version(result.Release) ||
                    (id == "core" && version != result.Core) ||
                    !Regex.IsMatch(hash, @"\A[0-9a-f]{64}\z") ||
                    !Regex.IsMatch(size, @"\A[1-9][0-9]{0,8}\z")) throw new InvalidDataException();
                long bytes = long.Parse(size, System.Globalization.CultureInfo.InvariantCulture);
                if (bytes > (id == "core" ? 256L : 64L) * 1024 * 1024) throw new InvalidDataException();
                result.Packages[pos] = new FeedPackage { Id=id, Version=version, Sha256=hash, Bytes=bytes };
            }
            return result;
        }

        private static bool SafeRedirect(Uri from, Uri to)
        {
            if (to == null || !to.IsAbsoluteUri || to.Scheme != Uri.UriSchemeHttps ||
                !to.IsDefaultPort || to.UserInfo.Length != 0 || to.Fragment.Length != 0 ||
                from.Host != "github.com") return false;

            // Accept the repository's asset CDN path only, never a different
            // GitHub repository, uploaded link, untrusted suffix or downgrade.
            if (to.Host == "release-assets.githubusercontent.com")
                return Regex.IsMatch(to.AbsolutePath, @"\A" + AssetRoot + @"[0-9a-fA-F-]{36}\z");
            if (to.Host != "github.com" || to.Query.Length != 0 ||
                !from.AbsoluteUri.StartsWith(Root + "latest/download/", StringComparison.Ordinal)) return false;
            string asset = from.Segments[from.Segments.Length - 1];
            return Regex.IsMatch(to.AbsoluteUri, @"\A" + Regex.Escape(Root + "download/v") +
                Number + "/" + Regex.Escape(asset) + @"\z");
        }

        private static byte[] GetBytes(Uri source, int limit)
        {
            byte[] result = null;
            Fetch(source, limit, stream => result = ReadBounded(stream, limit));
            return result;
        }

        private static void Fetch(Uri source, long limit, Action<Stream> receive)
        {
            // No credentials or cookies; certificate and host checks stay enabled.
            // Keep TLS selection local to this handler, outside AutoCAD's process.
            var handler = new HttpClientHandler {
                AllowAutoRedirect = false, UseCookies = false,
                SslProtocols = SslProtocols.Tls12
            };
            using (var client = new HttpClient(handler))
            using (var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(limit <= ManifestLimit ? 25 : 300)))
            {
                client.Timeout = TimeSpan.FromSeconds(15);
                client.DefaultRequestHeaders.UserAgent.ParseAdd("CadStudio-Updater/1");
                Uri uri = source;
                try
                {
                    for (int hop = 0; hop < 3; hop++)
                    {
                        using (var response = client.GetAsync(uri, HttpCompletionOption.ResponseHeadersRead,
                                                               deadline.Token).GetAwaiter().GetResult())
                        {
                            int status = (int)response.StatusCode;
                            if (status == 301 || status == 302 || status == 303 || status == 307 || status == 308)
                            {
                                Uri next = response.Headers.Location;
                                if (!SafeRedirect(uri, next)) throw new InvalidDataException();
                                uri = next;
                                continue;
                            }
                            if (status != 200) throw new WebException("GitHub HTTP " + status);
                            long? size = response.Content.Headers.ContentLength;
                            if (size.HasValue && (size.Value <= 0 || size.Value > limit))
                                throw new InvalidDataException();
                            using (var input = response.Content.ReadAsStreamAsync().GetAwaiter().GetResult())
                            using (deadline.Token.Register(input.Dispose))
                            {
                                if (input.CanTimeout) input.ReadTimeout = 15000;
                                receive(input);
                            }
                            return;
                        }
                    }
                    throw new InvalidDataException();
                }
                catch (HttpRequestException) { throw new WebException("GitHub is unavailable."); }
                catch (OperationCanceledException) { throw new WebException("GitHub request timed out."); }
                catch (ObjectDisposedException) { throw new WebException("GitHub request timed out."); }
            }
        }
    }
}
