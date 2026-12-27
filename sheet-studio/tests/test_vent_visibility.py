"""Ventilation diagrams and network tools must work in both launchers."""
import json
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import server
import vent_window


class VentVisibilityTests(unittest.TestCase):
    def start(self, handler):
        service = server.LocalApp(("127.0.0.1", 0), handler)
        service.app = vent_window.VentSession(service.server_address)
        self.addCleanup(service.server_close)
        worker = threading.Thread(target=service.serve_forever, args=(.02,), daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(service.shutdown)
        self.app = service.app

    def request(self, path, data=None):
        request = Request(self.app.origin + path, headers={"X-Local-Token": self.app.key},
                          data=None if data is None else json.dumps(data).encode())
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, response.read().decode()
        except HTTPError as exc:
            with exc:
                return exc.code, exc.read().decode()

    def check_pages(self):
        for path in ["/", "/?tool=axon", "/utility?tool=route", "/utility?tool=node",
                     "/utility?tool=size", "/utility?tool=label"]:
            code, html = self.request(path)
            self.assertEqual(code, 200, path)
            self.assertIn("ventilation.js", html)
            self.assertIn("vent-axon.js", html)
            self.assertIn("vent-axon.css", html)
        self.assertIn("room-area.js", self.request("/utility?tool=room")[1])
        self.assertIn("air-exchange.js", self.request("/utility?tool=balance")[1])
        for path in ["/air-exchange.js", "/air-exchange.css"]:
            self.assertEqual(self.request(path)[0], 200, path)
        code, result = self.request("/api/ventilation/balance", dict(
            rows=[dict(area=32, rooms=2, stove="gas", bath=1, wc=1)], selected=0, floors=16))
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(result)["building"], 2800)
        health = json.loads(self.request("/health")[1])
        self.assertTrue(health["roomThermal"] and health["airExchange"])
        self.assertTrue(health["ventAxon"])
        self.assertTrue(health["ventGuides"])
        self.assertTrue(health["ventBlocks"] and health["ventCheck"])
        self.assertIn("vent-check.js", self.request("/utility?tool=check")[1])
        for asset in ("/vent-check.css","/vent-check.js"):
            self.assertEqual(self.request(asset)[0], 200, asset)
        for action, method in (("check-layers", "layers"),("check","scan"),("check-locate","locate")):
            with patch.object(server.vent_review, method, return_value={"ok":True}) as check:
                raw = {"document":"101"}
                code, result = self.request("/api/ventilation/"+action, raw)
                self.assertEqual((code, json.loads(result)), (200, {"ok": True}), action)
                if method == "layers":
                    check.assert_called_once_with(raw)
                else:
                    check.assert_called_once_with(self.app,raw)
        for asset in ("/vent-blocks.js", "/vent-blocks.css"):
            self.assertEqual(self.request(asset)[0], 200, asset)
        for kind in ("pair", "assembly", "unit", "shaft", "end", "wall"):
            code, result = self.request("/api/ventilation/designs", {"kind": kind, "style": "tgv"})
            self.assertEqual(code, 200, kind)
            designs = json.loads(result)["designs"]
            self.assertEqual(len(designs), 5)
            self.assertEqual(len({json.dumps(x["lines"]) for x in designs}), 5, kind)
        for action, module, method in (("blocks", server.vent_blocks, "listing"),
                                       ("block-preview", server.vent_blocks, "preview"),
                                       ("block-insert", server.vent_blocks, "insert"),
                                       ("block-import", server.vent_import, "start")):
            with patch.object(module, method, return_value={"ok": True}) as handler:
                code, result = self.request("/api/ventilation/" + action, {"document": "101"})
                self.assertEqual((code, json.loads(result)), (200, {"ok": True}), action)
                handler.assert_called_once_with({"document": "101"})
        for path in ["/vent-axon.js", "/vent-axon.css", "/utility?tool=axon", "/utility?tool=network"]:
            self.assertEqual(self.request(path)[0], 200, path)
        self.assertIn("network.js", self.request("/utility?tool=network")[1])
        for tool in ("water","drain"):
            self.assertIn("services.js",self.request("/utility?tool="+tool)[1])
            self.assertIn("duct:"+tool,server.favorite_keys())
            status,raw=self.request("/api/network/open",dict(origin="example",medium=tool))
            self.assertEqual(status,200)
            data=json.loads(raw)
            self.assertEqual(data["result"]["medium"],tool)
            self.assertFalse(data["bound"])
        for filename in ("/services.css","/services.js"):
            self.assertEqual(self.request(filename)[0],200)
        with patch.object(server, "open_window") as launch:
            self.assertEqual(self.request("/api/window/utility", {"tool":"axon"})[0], 200)
            launch.assert_called_once()
            self.assertIn("tool=axon",launch.call_args.args[0])
        for key, method in (("read","capture"),("insert","insert")):
            with patch.object(server.vent_axon, method, return_value={"verified":True}) as handler:
                status, result = self.request("/api/ventilation/axon-" + key, {"document":"101"})
                self.assertEqual((status,json.loads(result)), (200, {"verified":True}))
                handler.assert_called_once()
        status, result = self.request("/api/ventilation/axon-preview", {"origin":"example","options":{}})
        self.assertEqual(status,200)
        self.assertEqual(len(json.loads(result)["digest"]),64)

    def test_main_menu(self):
        self.start(server.Handler)
        self.check_pages()

    def test_standalone(self):
        self.start(vent_window.VentHandler)
        self.check_pages()
