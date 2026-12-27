"""On-demand ventilation window with no access to the stamp store."""

import os
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import urlsplit, parse_qs

from server import Handler, Storage, LocalApp, Studio, UTILITIES, open_window, utility_page
from workspace import Workspace
from network_store import Networks
from model_store import Models, ACTIONS


class VentSession:
    read_cad = Studio.read_cad

    def __init__(self, address, data_path=None):
        self.language_store = Storage(data_path or Path(os.environ.get("LOCALAPPDATA", Path.home())) / "SheetStudio")
        self.workspace = Workspace(self.language_store)
        self.networks = Networks(self.language_store)
        self.models = Models(self.language_store)
        self.host = "%s:%s" % address
        self.origin = "http://" + self.host
        self.key = secrets.token_urlsafe(32)
        self.cad_lock = threading.Lock()
        self.last_seen = time.monotonic()


class VentHandler(Handler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if not self.allowed_host():
            return self.send_json({}, 403)
        if path == "/":
            tool = parse_qs(urlsplit(self.path).query).get("tool",["node"])[0]
            return self.respond(200,utility_page(self.server.app.key,tool),"text/html")
        if path in {"/api/language","/language.js","/language.css","/health","/utility","/api/cad","/api/pulse","/ventilation.js","/vent-blocks.js","/vent-blocks.css","/vent-axon.js",
                    "/vent-check.css","/vent-check.js","/vent-axon.css","/vent-window.js","/style.css","/ventilation.css","/favicon.ico",
                    "/room-area.js","/room-area.css","/air-exchange.js","/air-exchange.css","/network.js","/network.css",
                    "/services.js","/services.css","/heat.js","/heat.css",
                    "/model.js","/model.css","/model-add.js","/model-add.css","/model-scene.js"}:
            return super().do_GET()
        return self.send_json({},404)

    def do_POST(self):
        if self.path not in {"/api/ventilation/" + k for k in ("check", "check-layers", "check-locate",
                                                              "symbol", "designs", "blocks", "block-preview", "block-insert", "block-import",
                                                              "start", "context", "draw", "preview",
                                                               "balance","balance-open","balance-save","balance-recent","balance-import",
                                                               "living-area","axon-read", "axon-preview", "axon-insert")} | {
                "/api/cad/cancel","/api/room/read","/api/room/preview","/api/room/insert",
                "/api/language","/api/window/utility","/api/window/source",
                "/api/network/open","/api/network/solve","/api/network/copy","/api/network/insert","/api/network/xlsx",
                "/api/network/recent"} | {"/api/model/"+k for k in ACTIONS}:
            return self.send_json({}, 404)
        return super().do_POST()


def main(tool="node"):
    if tool not in UTILITIES:
        tool = "node"
    with LocalApp(("127.0.0.1", 0), VentHandler) as server:
        server.app = VentSession(server.server_address)
        server.timeout = 1
        open_window(server.app.origin + ("/?tool="+tool if tool in ("axon","room","balance","check") else "/"))
        # Give Edge time to launch and tolerate throttled timers in a background tab.
        while time.monotonic() - server.app.last_seen < 180 or server.app.cad_lock.locked():
            server.handle_request()


if __name__ == "__main__":
    import sys
    main("room" if "--room" in sys.argv else "axon" if "--axon" in sys.argv else
         "balance" if "--balance" in sys.argv else "node")
