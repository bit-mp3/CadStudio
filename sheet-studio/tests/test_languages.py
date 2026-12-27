"""Translation catalogs, first run and shared preferences. No CAD required."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import languages
import server
import vent_window


class LanguageTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.store = server.Storage(self.path)

    def test_first_run_and_restored_preference(self):
        self.assertEqual(languages.preference(self.store), {"language": "", "messages": {}})
        self.assertFalse((self.path / "language.json").exists())
        self.store.write("stamp", {"title": "Проверка"})
        for code in languages.CODES:
            response = languages.preference(self.store, {"language": code})
            self.assertEqual(response["language"], code)
            self.assertEqual(languages.preference(server.Storage(self.path)), response)
            self.assertEqual(languages.preference(self.store, known=code), {"language": code, "unchanged": True})
            self.assertEqual(self.store.read("stamp", {}), {"title":"Проверка"})

    def test_bad_preference_does_not_break_startup(self):
        for raw in ("{", "[]", '{"language":"./en"}', '{"language":[]}'):
            (self.path / "language.json").write_text(raw, encoding="utf-8")
            self.assertEqual(languages.current(self.store), "")

    def test_cannot_change_arbitrary_paths(self):
        for data in ({}, {"language": "en", "path": "stamp"}, {"language": []},
                     {"language": "../stamp"}, {"language": "EN"}, {"language": None}):
            with self.assertRaises(ValueError):
                languages.preference(self.store, data)
        self.assertFalse(any(self.path.iterdir()))

    def test_catalogs_and_placeholders(self):
        def unique(rows):
            self.assertEqual(len(dict(rows)), len(rows))
            return dict(rows)
        for file in languages.CATALOGS:
            rows = json.loads((languages.ROOT / file).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
            for key, translations in rows.items():
                with self.subTest(file=file, key=key):
                    self.assertEqual(len(translations), len(languages.COLUMNS))
                    params = set(re.findall(r"{\d+}", key))
                    for value in translations:
                        self.assertTrue(value.strip())
                        self.assertEqual(set(re.findall(r"{\d+}", value)), params)

    def test_all_commands_and_tools(self):
        items = json.loads(server.COMMANDS.read_text(encoding="utf-8-sig"))
        self.assertEqual(len(items), 73)
        controls = {"Ведомость листов", "Редактор штампа", "Площадь комнаты", "Воздухообмен квартир",
                    "Подбор сечения", "Трасса по оси", "Вентблок и шахта", "Проверка трасс",
                    "Марки воздуховодов", "Язык интерфейса", "Найти команду…"}
        for code in languages.COLUMNS:
            messages = languages.messages(code)
            self.assertFalse(({item[k] for item in items for k in ("label", "group")} | controls) - messages.keys())
            self.assertNotEqual(messages["Подпись"], messages["air/Подпись"])

    def test_main_and_utility_sessions(self):
        for handler in (server.Handler, vent_window.VentHandler):
            with server.LocalApp(("127.0.0.1", 0), handler) as http:
                url = "http://127.0.0.1:" + str(http.server_address[1])
                http.app = (server.Studio(self.store, url) if handler is server.Handler
                            else vent_window.VentSession(http.server_address, self.path))
                worker = threading.Thread(target=http.serve_forever, args=(.02,), daemon=True)
                worker.start()
                try:
                    def call(path, body=None, token=True):
                        headers = {"X-Local-Token": http.app.key} if token else {}
                        req = Request(url + path, headers=headers,
                                      data=json.dumps(body).encode() if body is not None else None)
                        try:
                            with urlopen(req, timeout=3) as f:
                                return f.status, f.read().decode()
                        except HTTPError as e:
                            with e:
                                return e.code, e.read().decode()
                    for path in ("/", "/utility?tool=check", "/utility?tool=room"):
                        self.assertIn("/language.js", call(path)[1])
                    self.assertEqual(call("/api/language", token=False)[0], 403)
                    self.assertEqual(call("/api/ventilation/balance-open", {"manual":True}, False)[0], 403)
                    self.assertEqual(call("/api/ventilation/balance-save", {}, False)[0], 403)
                    with patch("workspace.active_drawing", side_effect=server.autocad.CadError("No DWG")):
                        self.assertEqual(call("/api/ventilation/balance-open", {})[0], 409)
                    manual = json.loads(call("/api/ventilation/balance-open", {"manual":True})[1])
                    self.assertEqual(manual["revision"], 0)
                    self.assertTrue(manual["binding"])
                    if handler is server.Handler:
                        self.assertEqual(call("/api/favorites", token=False)[0], 403)
                        self.assertEqual(call("/api/favorites", {"command":"CSTSHEETSTAMP","active":True}, False)[0], 403)
                        self.assertEqual(call("/api/favorites", {"command":"unknown","active":True})[0], 409)
                        self.assertEqual(json.loads(call("/api/favorites")[1]), [])
                        self.assertEqual(call("/api/book/people/preview", {}, False)[0], 403)
                    else:
                        self.assertEqual(call("/api/favorites")[0], 404)
                        self.assertEqual(call("/api/book/people/preview", {})[0], 404)
                    self.assertEqual(call("/api/language", {"language":"de"}, False)[0], 403)
                    self.assertEqual(call("/api/language", {"language":"../stamp"})[0], 409)
                    self.assertEqual(json.loads(call("/api/language")[1])["language"],
                                     "" if handler is server.Handler else "en")
                    code = "en" if handler is server.Handler else "ar"
                    result = json.loads(call("/api/language", {"language":code})[1])
                    self.assertEqual(result["language"], code)
                    self.assertIn("Проверка трасс", result["messages"])
                    self.assertTrue(json.loads(call("/api/language?known="+code)[1])["unchanged"])
                finally:
                    http.shutdown()
                    worker.join(2)
