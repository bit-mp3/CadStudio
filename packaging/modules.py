"""Build the four optional CadStudio updates from the same bundle as full Setup."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile


# These lists are the entire writable surface of the module installers.
# Shared interfaces (server, COM, launcher, native DLLs) require a core release.
FILES = {
    "sheets": """drawing.py drawing.js drawing-terms.json stamp.py stamp_forms.py hybrid.js hybrid.css hybrid-sheets.js
                 hybrid-sheets.css hybrid-templates.js hybrid-templates.css""",
    "ventilation": """air_exchange.py air-exchange.css air-exchange.js
                      axon_selection.py duct_path.py tgv_axis.lin tgv_axon.py
                      tgv_layers.py tgv_path.py tgv_reference.py tgv_shade.py tgv_style.py
                      vent_axon.py vent_blocks.py vent_commands.py vent_import.py
                      vent_import.lsp vent_review.py vent_rules.py vent_scan.py
                      vent_symbols.py vent_window.py ventilation.py vent-window.js
                      vent-axon.js vent-axon.css vent-blocks.js vent-blocks.css
                      vent-check.js vent-check.css ventilation.js ventilation.css""",
    "areas": "room_area.py room_geometry.py room-area.js room-area.css",
    "languages": """languages.py language.js language.css lang-air.json
                    lang-systems.json lang-sheets.json lang-commands.json lang-ui.json""",
}
MODULES = {name: tuple("Contents/app/" + file for file in files.split())
           for name, files in FILES.items()}
MODULES["ventilation"] += ("Contents/legacy/vent_import.lsp",)
ASSETS = {"core": "CadStudio-Setup-x64.exe",
          **{name: f"CadStudio-Update-{name}-x64.exe" for name in MODULES}}
MANIFEST = "CadStudio-updates.json"


def version_tuple(text):
    if not isinstance(text, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}", text):
        raise ValueError("Expected three numeric version components without padding.")
    result = tuple(map(int, text.split(".")))
    if max(result) > 65535:
        raise ValueError("Version components must be in 0..65535.")
    return result


def _marker(module):
    return "CadStudio.version" if module == "core" else f"Contents/modules/{module}.version"


def write_markers(dest, version, versions=None):
    """Call from the full bundle builder. Omitted versions default to the core."""
    version_tuple(version)
    if versions is None:
        versions = {}
    if not isinstance(versions, dict) or set(versions) - MODULES.keys():
        raise ValueError("Unsupported module name.")
    resolved = {name: versions.get(name, version) for name in MODULES}
    for text in resolved.values():
        version_tuple(text)
    folder = Path(dest) / "Contents" / "modules"
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in resolved.items():
        (Path(dest) / _marker(name)).write_bytes(text.encode("ascii"))


def _local_file(base, relative):
    root = Path(base).resolve()
    file = root / relative
    if file.is_symlink() or file.resolve() != file:
        raise ValueError(f"Invalid package path {relative}.")
    return file


def _max_size(name):
    return (256 if name == "core" else 64) * 1024**2


def read_versions(bundle):
    result = {}
    for name in ASSETS:
        raw = _local_file(bundle, _marker(name)).read_bytes()
        text = raw.decode("ascii")
        version_tuple(text)
        result[name] = text
    return result


def _hash(file):
    digest = sha256()
    with file.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def write_manifest(output, release, bundle):
    """Produce the release index only after all five final EXEs exist."""
    top = version_tuple(release)
    versions = read_versions(bundle)
    packages = []
    for name, filename in ASSETS.items():
        if version_tuple(versions[name]) > top:
            raise ValueError(f"{name} cannot be newer than the release.")
        path = _local_file(output, filename)
        size = path.stat().st_size
        with path.open("rb") as f:
            if f.read(2) != b"MZ" or not 2 < size <= _max_size(name):
                raise ValueError(f"Invalid installer {filename}.")
        packages.append(dict(id=name, version=versions[name], bytes=size, sha256=_hash(path)))
    data = dict(schema=1, release=release, core=versions["core"], packages=packages)
    with (Path(output) / MANIFEST).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return data


def _script(bundle, module, versions):
    """Compile from stdin so the script does not retain private build paths."""
    template = Path(__file__).with_name("Module.iss").read_text(encoding="utf-8-sig")
    install, before, after = [], [], []
    for relative in (*MODULES[module], _marker(module)):
        path = _local_file(bundle, relative)
        if not path.is_file():
            raise ValueError(f"Missing or invalid package file {relative}.")
        windows = relative.replace("/", "\\")
        folder = windows.rsplit("\\", 1)[0]
        record = f'Source: "{windows}"; DestDir: "{{app}}\\{folder}"; Flags: ignoreversion'
        if relative == _marker(module):
            # Inno can let a user skip an inaccessible file. Verify before advancing.
            record += "; BeforeInstall: VerifyPayload"
        else:
            after.append(f"  CheckFile('{windows}', '{_hash(path)}');")
        install.append(record)
        before.append(f"  if not SafeFile(target + '\\{windows}') then exit;")
    return (template.replace("@@MODULE@@", module)
            .replace("@@CORE@@", versions["core"])
            .replace("@@VERSION@@", versions[module])
            .replace("@@FILES@@", "\n".join(install))
            .replace("@@PRECHECK@@", "\n".join(before))
            .replace("@@VERIFY@@", "\n".join(after)))


def _unique_pairs(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate key in the previous manifest.")
    return dict(pairs)


def _reusable(previous, source, versions):
    """Use only a previous local build verified by its publisher before invoking this tool."""
    root = Path(previous).resolve()
    old = root / "CadStudio.bundle"
    if not old.is_dir() or old.resolve() != old:
        raise ValueError("Expected the previous CadStudio.bundle in the build directory.")
    index = _local_file(root, MANIFEST)
    if index.stat().st_size > 64 * 1024:
        raise ValueError("The previous manifest is too large.")
    feed = json.loads(index.read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs)
    if (not isinstance(feed, dict) or set(feed) != {"schema", "core", "release", "packages"}
            or type(feed["schema"]) is not int or feed["schema"] != 1
            or not isinstance(feed["packages"], list) or len(feed["packages"]) != len(ASSETS)):
        raise ValueError("Invalid previous manifest.")
    prior = read_versions(old)
    if feed["core"] != prior["core"]:
        raise ValueError("Previous core marker and manifest disagree.")
    release = version_tuple(feed["release"])
    rows = {}
    for row in feed["packages"]:
        if not isinstance(row, dict) or set(row) != {"id", "version", "bytes", "sha256"}:
            raise ValueError("Invalid package in the previous manifest.")
        name = row["id"]
        if (not isinstance(name, str) or name not in ASSETS or name in rows
                or row["version"] != prior[name] or version_tuple(row["version"]) > release
                or type(row["bytes"]) is not int or not 2 < row["bytes"] <= _max_size(name)
                or not isinstance(row["sha256"], str) or not re.fullmatch("[0-9a-f]{64}", row["sha256"])):
            raise ValueError("Previous package metadata or version marker mismatch.")
        if version_tuple(versions[name]) < version_tuple(prior[name]):
            raise ValueError(f"{name} cannot be downgraded.")
        rows[name] = row

    # Mini installers embed their exact target core. Never reuse them across cores.
    if versions["core"] != prior["core"]:
        return {}
    ready = {}
    for name, members in MODULES.items():
        if versions[name] != prior[name]:
            continue
        for relative in members:
            if _local_file(old, relative).read_bytes() != _local_file(source, relative).read_bytes():
                raise ValueError(f"{relative} changed. Increase the {name} module version.")
        # Keep the verified bytes, avoiding a second read of a potentially changed EXE.
        row = rows[name]
        with _local_file(root, ASSETS[name]).open("rb") as f:
            body = f.read(row["bytes"] + 1)
        if (len(body) != row["bytes"] or not body.startswith(b"MZ")
                or sha256(body).hexdigest() != row["sha256"]):
            raise ValueError(f"Unverified previous installer for {name}.")
        ready[name] = body
    return ready


def build(bundle, output, iscc, previous=None):
    source, result, compiler = (Path(p).resolve() for p in (bundle, output, iscc))
    if not compiler.is_file() or compiler.name.casefold() != "iscc.exe":
        raise ValueError("Specify the path to the Inno Setup command-line compiler.")
    versions = read_versions(source)
    result.mkdir(parents=True, exist_ok=True)
    ready = {} if previous is None else _reusable(previous, source, versions)
    scripts = {name: _script(source, name, versions) for name in MODULES if name not in ready}
    for name in MODULES:
        if (result / ASSETS[name]).exists():
            raise FileExistsError(f"Use a fresh output directory for {ASSETS[name]}.")
    for name, body in ready.items():
        with (result / ASSETS[name]).open("xb") as dest:
            dest.write(body)
        print(ASSETS[name], versions[name], "reused", flush=True)
    for name, script in scripts.items():
        # A regular UTF-8 stream avoids splitting a multibyte character at a pipe
        # boundary in ISCC 6. The scratch handle belongs to this process only.
        with tempfile.TemporaryFile() as stream:
            stream.write(script.encode("utf-8-sig"))
            stream.seek(0)
            subprocess.run([compiler, "/Q", f"/O{result}", "-"], stdin=stream, cwd=source, check=True)
        if not (result / ASSETS[name]).is_file():
            raise RuntimeError(f"No installer for {name}.")
        print(ASSETS[name], versions[name], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("bundle", "output", "iscc"):
        parser.add_argument("--" + arg, required=True, type=Path)
    parser.add_argument("--release", help="Write the manifest for this release, without a v prefix.")
    parser.add_argument("--previous", type=Path,
                        help="Previously verified local build with CadStudio.bundle, EXEs and manifest.")
    args = parser.parse_args()
    build(args.bundle, args.output, args.iscc, args.previous)
    if args.release is not None:
        write_manifest(args.output, args.release, args.bundle)
        print(MANIFEST)
