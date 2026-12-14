using System;
using System.IO;
using System.Security.Cryptography;

namespace CadStudio
{
    internal static class ManifestTrust
    {
        internal static bool Verify(byte[] manifest, byte[] signature)
        {
            if (manifest == null || manifest.Length == 0 || signature == null || signature.Length != 384)
                return false;
            var options = new CspParameters(24) { Flags = CspProviderFlags.CreateEphemeralKey };
            try
            {
                using (var rsa = new RSACryptoServiceProvider(options))
                using (var xml = new StreamReader(typeof(ManifestTrust).Assembly.GetManifestResourceStream("PublisherKey.xml")))
                {
                    rsa.PersistKeyInCsp = false;
                    rsa.FromXmlString(xml.ReadToEnd());
                    return rsa.PublicOnly && rsa.KeySize == 3072 && rsa.VerifyData(manifest, "SHA256", signature);
                }
            }
            catch (CryptographicException) { return false; }
        }
    }
}
