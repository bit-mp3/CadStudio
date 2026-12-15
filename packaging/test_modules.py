"""Offline release checks. Set CADSTUDIO_TEST_ISCC to a trusted ISCC.exe for Windows smoke tests."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import bundle
import modules


def fixture(bundle, versions=None):
    """A synthetic bundle. No files, profiles or registry entries from a real install."""
    for module, paths in modules.MODULES.items():
        for relative in paths:
            path = bundle / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((module + "/" + relative).encode("ascii"))
    for name in ("CadStudio.test", "PackageContents.xml", "Contents/app/server.py"):
        (bundle / name).write_bytes(b"untouched")
    (bundle / "CadStudio.version").write_bytes(b"1.7.0")
    modules.write_markers(bundle, "1.7.0", versions)


class Packages(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.output = Path(temp.name)
        self.bundle = self.output / "CadStudio.bundle"
        fixture(self.bundle, {"sheets": "1.7.10"})

    def test_font_helper_is_shared_by_the_core_and_updates_require_that_core(self):
        self.assertEqual(bundle.APP_FILES.count("gost_font.py"), 1)
        self.assertEqual(len(bundle.APP_FILES), len(set(bundle.APP_FILES)))
        self.assertGreaterEqual(modules.version_tuple(bundle.VER), (1, 8, 1))
        versions = dict.fromkeys(modules.ASSETS, bundle.VER)
        for module, files in modules.MODULES.items():
            with self.subTest(module=module):
                self.assertNotIn("Contents/app/gost_font.py", files)
                script = modules._script(self.bundle, module, versions)
                self.assertIn(f"if core <> '{bundle.VER}' then exit;", script)

    def test_numeric_versions(self):
        self.assertEqual(modules.version_tuple("0.1.65535"), (0, 1, 65535))
        for value in (None, (), "1.7.00", "1.07.0", "+1.7.0", "1.7.0.0", "1.7.0\n",
                      "1.7.0-beta", "1.7.65536", "1.7.2\u0663", "v1.7.0", " 1.7.0"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                modules.version_tuple(value)

    def test_markers_are_independent(self):
        expected = {"core": "1.7.0", "sheets": "1.7.10", "areas": "1.7.0",
                    "languages": "1.7.0", "ventilation": "1.7.0"}
        for override in ({"core": "1.8.0"}, {"../bad": "1.7.0"}, {"areas": "2.0"}):
            with self.assertRaises(ValueError):
                modules.write_markers(self.bundle, "1.7.0", override)
            self.assertEqual(modules.read_versions(self.bundle), expected)
        marker = self.bundle / "Contents/modules/sheets.version"
        self.assertEqual(marker.read_bytes(), b"1.7.10")
        for value in (b"1.7.0\r\n", b"\xef\xbb\xbf1.7.0", b"01.7.0"):
            marker.write_bytes(value)
            with self.assertRaises(ValueError):
                modules.read_versions(self.bundle)

    def test_packages_are_disjoint_and_markers_are_last(self):
        seen = set()
        for module, paths in modules.MODULES.items():
            script = modules._script(self.bundle, module, modules.read_versions(self.bundle))
            self.assertNotIn("@@", script)
            files = script.split("[Files]")[1].split("[Code]")[0].strip().splitlines()
            sources = [line.split('"')[1].replace("\\", "/") for line in files]
            self.assertEqual(sources, [*paths, f"Contents/modules/{module}.version"])
            self.assertIn("BeforeInstall: VerifyPayload", files[-1])
            self.assertEqual(script.count("  CheckFile('"), len(paths))
            self.assertFalse(seen.intersection(sources))
            self.assertEqual(len(set(sources)), len(sources))
            seen.update(sources)
        for source in seen:
            self.assertTrue(source.startswith(("Contents/app/", "Contents/legacy/", "Contents/modules/")))
            self.assertNotIn("*", source)
            self.assertNotIn("..", source)
            self.assertNotIn(Path(source).name, {"server.py", "autocad.py", "gost_font.py", "app.js", "index.html"})
            self.assertNotIn(Path(source).suffix.lower(), {".exe", ".dll"})
        self.assertIn("Contents/legacy/vent_import.lsp", modules.MODULES["ventilation"])

    def test_manifest(self):
        for name, asset in modules.ASSETS.items():
            (self.output / asset).write_bytes(b"MZ" + name.encode("ascii"))
        with self.assertRaises(ValueError):
            modules.write_manifest(self.output, "1.7.9", self.bundle)
        data = modules.write_manifest(self.output, "1.7.10", self.bundle)
        self.assertEqual(data, json.loads((self.output / "CadStudio-updates.json").read_bytes()))
        self.assertEqual(set(data), {"schema", "core", "release", "packages"})
        self.assertEqual((data["schema"], data["core"], data["release"]), (1, "1.7.0", "1.7.10"))
        self.assertEqual([row["id"] for row in data["packages"]],
                         ["core", "sheets", "ventilation", "areas", "languages"])
        for row in data["packages"]:
            name = row["id"]
            body = b"MZ" + name.encode("ascii")
            self.assertEqual(row, dict(id=name, version="1.7.10" if name == "sheets" else "1.7.0",
                                       bytes=len(body), sha256=hashlib.sha256(body).hexdigest()))
        with self.assertRaises(FileExistsError):
            modules.write_manifest(self.output, "1.7.10", self.bundle)

    def test_missing_and_invalid_installers(self):
        with self.assertRaises(FileNotFoundError):
            modules.write_manifest(self.output, "1.7.10", self.bundle)
        (self.output / "CadStudio-Setup-x64.exe").write_bytes(b"not an executable")
        with self.assertRaises(ValueError):
            modules.write_manifest(self.output, "1.7.10", self.bundle)
        self.assertFalse((self.output / modules.MANIFEST).exists())

    def previous_build(self):
        old = self.output / "previous"
        fixture(old / "CadStudio.bundle", {"sheets": "1.7.10"})
        for name, asset in modules.ASSETS.items():
            (old / asset).write_bytes(b"MZ" + name.encode("ascii"))
        modules.write_manifest(old, "1.7.10", old / "CadStudio.bundle")
        return old

    def test_only_unchanged_modules_reused(self):
        old = self.previous_build()
        modules.write_markers(self.bundle, "1.7.0", {"sheets": "1.7.10", "areas": "1.7.11"})
        (self.bundle / "Contents/app/room_area.py").write_bytes(b"new")
        reused = modules._reusable(old, self.bundle, modules.read_versions(self.bundle))
        self.assertEqual(reused, {name: b"MZ" + name.encode("ascii")
                                  for name in ("sheets", "ventilation", "languages")})
        (self.bundle / "CadStudio.version").write_bytes(b"1.8.0")
        self.assertEqual(modules._reusable(old, self.bundle, modules.read_versions(self.bundle)), {})

    def test_refuse_payload_change_without_version_bump(self):
        old = self.previous_build()
        for relative in ("Contents/app/room_area.py", "Contents/legacy/vent_import.lsp"):
            file = self.bundle / relative
            data = file.read_bytes()
            file.write_bytes(data[:-1] + b"!")
            with self.assertRaisesRegex(ValueError, "Increase the .* module version"):
                modules._reusable(old, self.bundle, modules.read_versions(self.bundle))
            file.write_bytes(data)
        modules.write_markers(self.bundle, "1.7.0", {"sheets": "1.7.9"})
        with self.assertRaisesRegex(ValueError, "downgraded"):
            modules._reusable(old, self.bundle, modules.read_versions(self.bundle))

    def test_refuse_tampering_before_writing_updates(self):
        old = self.previous_build()
        compiler = self.output / "ISCC.exe"
        compiler.touch()  # Must fail in preflight, without invoking any compiler.
        index = old / modules.MANIFEST
        original = index.read_bytes()
        installer = old / modules.ASSETS["languages"]
        for key, value in (("id", "areas"), ("version", "1.7.1"), ("bytes", 3),
                           ("sha256", "0" * 64), ("id", "../languages")):
            data = json.loads(original)
            data["packages"][-1][key] = value
            index.write_text(json.dumps(data), encoding="utf-8")
            with self.subTest(key=key), self.assertRaises(ValueError):
                modules.build(self.bundle, self.output, compiler, previous=old)
        index.write_bytes(original)
        for bad in (b"MZlanguageX", b"MZtruncated file"):
            installer.write_bytes(bad)
            with self.assertRaisesRegex(ValueError, "Unverified previous installer"):
                modules.build(self.bundle, self.output, compiler, previous=old)
        self.assertFalse(any((self.output / name).exists() for name in modules.ASSETS.values()))

    @unittest.skipUnless(os.name == "nt" and os.environ.get("CADSTUDIO_TEST_ISCC"),
                         "Requires Windows and a trusted Inno Setup compiler")
    def test_staged_windows_installer(self):
        target = self.output / "Тест QA" / "CadStudio.bundle"
        fixture(target)
        versions = {name: "1.7.1" for name in modules.MODULES}
        modules.write_markers(self.bundle, "1.7.0", versions)
        modules.build(self.bundle, self.output, os.environ["CADSTUDIO_TEST_ISCC"])

        def install(module, language="en", stage=1, folder=self.output):
            command = [folder / modules.ASSETS[module], "/CURRENTUSER", f"/STAGE={stage}",
                       f"/DIR={target}", "/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES",
                       "/SP-", f"/LANG={language}"]
            return subprocess.run(command, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW).returncode

        marker = target / "Contents/modules/sheets.version"
        core = target / "CadStudio.version"
        file = target / "Contents/app/stamp.py"
        file.write_bytes(b"old")
        core.write_bytes(b"1.8.0")
        self.assertNotEqual(install("sheets"), 0)
        core.write_bytes(b"1.7.0")
        self.assertNotEqual(install("sheets", stage=0), 0)
        for invalid in (b"1.7.10", b"1.7.1", b"01.7.0", b"1.7.0\r\n"):
            marker.write_bytes(invalid)
            self.assertNotEqual(install("sheets"), 0)
            self.assertEqual(marker.read_bytes(), invalid)
        self.assertEqual(file.read_bytes(), b"old")
        marker.write_bytes(b"1.7.0")
        for module, lang in zip(modules.MODULES, ("ru", "de", "fr", "ar"), strict=True):
            for path in modules.MODULES[module]:
                (target / path).write_bytes(b"old")
            self.assertEqual(install(module, lang), 0)
            for path in modules.MODULES[module]:
                self.assertEqual((target / path).read_bytes(), (self.bundle / path).read_bytes())
        self.assertEqual(modules.read_versions(target), {"core": "1.7.0", **versions})
        self.assertEqual((target / "Contents/app/server.py").read_bytes(), b"untouched")
        self.assertFalse(list(target.glob("unins*")))

        # Publish one changed module on the same core. The other three EXEs must
        # stay byte-identical so the update center can use their cached downloads.
        (self.output / modules.ASSETS["core"]).write_bytes(b"MZsetup")
        modules.write_manifest(self.output, "1.7.1", self.bundle)
        next_build = self.output / "next"
        next_bundle = next_build / "CadStudio.bundle"
        fixture(next_bundle, {**versions, "languages": "1.7.2"})
        (next_bundle / "Contents/app/lang-air.json").write_bytes(b"{}")
        modules.build(next_bundle, next_build, os.environ["CADSTUDIO_TEST_ISCC"], previous=self.output)
        for name in modules.MODULES:
            file = modules.ASSETS[name]
            same = (self.output / file).read_bytes() == (next_build / file).read_bytes()
            self.assertEqual(same, name != "languages")
        self.assertFalse((next_build / modules.ASSETS["core"]).exists())
        self.assertEqual(install("languages", folder=next_build), 0)
        self.assertEqual((target / "Contents/app/lang-air.json").read_bytes(), b"{}")
        self.assertEqual(modules.read_versions(target)["languages"], "1.7.2")


if __name__ == "__main__":
    unittest.main()
