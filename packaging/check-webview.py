"""Verify the bundled UI in a hidden native WebView2 with mock CAD documents.

Run with the staged bundle's embedded Python. All profiles, files and HTTP
sessions are private to this process. No CAD installation or UI input needed.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time


HERE = Path(__file__).resolve().parent
CONTENTS = Path(sys.executable).resolve().parents[1]
LIBRARIES = ("Microsoft.Web.WebView2.Core.dll", "Microsoft.Web.WebView2.WinForms.dll", "WebView2Loader.dll")


def build(folder):
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    for name in LIBRARIES:
        shutil.copyfile(CONTENTS / "compat" / name, folder / name)
    exe = folder / "check-webview.exe"
    subprocess.run([
        compiler, "/nologo", "/utf8output", "/target:exe", "/platform:x64", "/codepage:65001",
        "/r:System.Drawing.dll", "/r:System.Windows.Forms.dll", "/r:System.Web.Extensions.dll",
        *("/r:" + name for name in LIBRARIES[:2]), "/out:" + exe.name, HERE / "check-webview.cs",
    ], cwd=folder, timeout=60, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return exe


def check(qa, exe, name):
    profile = exe.parent / ("browser-" + name)
    errors = []

    class TestServer(qa.server.LocalApp):
        def handle_error(self, request, client_address):
            errors.append(sys.exc_info()[1])
            super().handle_error(request, client_address)

    with TestServer(("127.0.0.1", 0), qa.DemoHandler) as http:
        test = qa.fixture(http, exe.parent / ("store-" + name))
        try:
            if name == "nano":
                qa.nano_fixture(test)
            worker = threading.Thread(target=http.serve_forever, daemon=True)
            worker.start()
            try:
                result = subprocess.run([exe, http.app.origin, profile, name], cwd=exe.parent,
                                        env=dict(os.environ, WEBVIEW2_USER_DATA_FOLDER=str(profile)),
                                        capture_output=True, text=True, errors="replace", timeout=120,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
                print(result.stdout, end="", flush=True)
                if result.returncode:
                    raise RuntimeError(result.stderr[:700] or "WebView2 test did not complete.")
            finally:
                http.shutdown()
                worker.join(timeout=5)
                if worker.is_alive():
                    raise RuntimeError("The test HTTP server did not stop.")
        finally:
            test.doCleanups()
    if errors:
        raise RuntimeError("HTTP request failed in the embedded server.") from errors[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, help="Existing scratch directory")
    args = parser.parse_args()
    if not sys.flags.isolated or not (CONTENTS / "app/server.py").is_file():
        parser.error("Use CadStudio.bundle/Contents/runtime/python.exe from a trusted local build.")
    # Keep every production import on the bundled runtime. Only tests and the
    # mock CAD fixture come from the source checkout containing this script.
    import server
    if Path(server.__file__).resolve().parent != CONTENTS / "app":
        parser.error("Expected the HTTP server from the staged bundle.")
    sys.path.append(str(HERE))
    import qa_studio
    sys.path.remove(str(qa_studio.APP))
    with tempfile.TemporaryDirectory(prefix="cadstudio-webview-", dir=args.work) as temp:
        folder = Path(temp).resolve()
        exe = build(folder)
        for host in ("acad", "nano"):
            check(qa_studio, exe, host)
        # WebView2 can briefly retain profile locks after disposing the control.
        for _ in range(30):
            try:
                for host in ("acad", "nano"):
                    profile = folder / ("browser-" + host)
                    if profile.exists():
                        shutil.rmtree(profile)
                break
            except OSError:
                time.sleep(.15)


if __name__ == "__main__":
    main()
