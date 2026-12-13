"""Use a private fixture to exercise the installer without writing to AutoCAD."""
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

try:
    import install_autocad as installer
except ImportError:
    installer = None


@unittest.skipIf(installer is None, "Requires AutoCAD Python with pywin32")
class ProfileCacheTests(unittest.TestCase):
    def setUp(self):
        testdir = tempfile.TemporaryDirectory()
        self.addCleanup(testdir.cleanup)
        self.base = Path(testdir.name).resolve()
        self.profile = self.base / "profile"
        self.cache = self.profile / "rus/Support/CadStudio.cuix"
        self.old = b"old"
        self.sha = hashlib.sha256(self.old).hexdigest()

    def test_only_exact_original_may_change(self):
        self.assertIsNone(installer.cached_ribbon_update(self.profile, b"new", self.sha))
        installer.put(self.cache, b"custom")
        with self.assertRaises(RuntimeError):
            installer.cached_ribbon_update(self.profile, b"new", self.sha)
        self.assertEqual(self.cache.read_bytes(), b"custom")
        installer.put(self.cache, self.old)
        self.assertEqual(installer.cached_ribbon_update(self.profile, b"new", self.sha), (self.cache, self.old))
        self.assertIsNone(installer.cached_ribbon_update(self.profile, self.old, self.sha))

    def test_cancel_and_retry(self):
        root = installer.ROOT
        bundle = self.base / "program" / installer.BUNDLE_PATH
        prior = root.parent / "work/ribbon-check/before/installed"
        if not prior.is_dir():
            self.skipTest("Preinstallation fixture is absent")
        installer.put(bundle / "PackageContents.xml", installer.manifest_bytes())
        for f in ("CadStudio.cuix", "CadStudio.lsp"):
            installer.put(bundle / "Contents" / f, (prior / f).read_bytes())
            installer.put(self.base / "AutoCAD" / f, (root / "AutoCAD" / f).read_bytes())
        cached = self.base / "profile/Autodesk/AutoCAD 2027/R26.0/rus/Support/CadStudio.cuix"
        installer.put(cached, (prior / "CadStudio.cuix").read_bytes())
        def copy(files, target, *, only_ribbon):
            self.assertTrue(only_ribbon)
            self.assertEqual(set(files), {Path("Contents/CadStudio.cuix"), Path("Contents/CadStudio.lsp")})
            self.assertEqual(target, bundle)
            for f, data in files.items():
                installer.put(target / f, data)
        env = {"ProgramFiles": str(self.base / "program"), "APPDATA": str(self.base / "profile")}
        with patch.dict(os.environ, env), patch.object(installer, "ROOT", self.base):
            with patch.object(installer, "elevated_copy", side_effect=PermissionError()):
                with self.assertRaises(PermissionError):
                    installer.update_ribbon()
            self.assertEqual(cached.read_bytes(), (prior / "CadStudio.cuix").read_bytes())
            with patch.object(installer, "elevated_copy", side_effect=copy) as service:
                installer.update_ribbon()
                installer.update_ribbon()
                service.assert_called_once()
            self.assertEqual(cached.read_bytes(), (root / "AutoCAD/CadStudio.cuix").read_bytes())
            backups = list((self.base / "backups").glob("*/profile/CadStudio.cuix"))
            self.assertTrue(backups)
            self.assertEqual(backups[0].read_bytes(), (prior / "CadStudio.cuix").read_bytes())
