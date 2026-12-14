import contextlib
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import autocad
import vent_review


class RouteReviewTests(unittest.TestCase):
    def setUp(self):
        self.app = SimpleNamespace()
        self.cad = Mock()
        self.variables = dict(TILEMODE=1, CVPORT=2, INSUNITS=4)
        self.doc = SimpleNamespace(HWND=22, Application=self.cad, FullName="Test.dwg",
                                   GetVariable=self.variables.__getitem__,
                                   HandleToObject=lambda handle: SimpleNamespace(Handle=handle))
        self.cad.ActiveDocument = self.doc
        self.raw = dict(document="22", scope="selection", tolerance=12, openEnds=False)
        self.data = dict(paths=[
            dict(handle="01", system="s", points=[[1000,0,0],[0,0,0]]),
            dict(handle="02", system="s", points=[[1012,0,0],[2000,0,0]])],
            walls=[], anchors=[], warnings=[])
        self.enterContext(patch.object(autocad, "document", lambda:contextlib.nullcontext(self.doc)))
        self.capture = self.enterContext(patch.object(vent_review, "capture", return_value=self.data))
        self.enterContext(patch.object(autocad, "array", tuple))

    def test_explicit_navigation_only(self):
        result = vent_review.scan(self.app, self.raw)
        self.capture.assert_called_once_with(self.doc, "selection", "")
        self.assertEqual(result["segments"], 2)
        self.assertEqual(result["issues"][0]["distance"], 12)
        self.assertFalse(self.cad.ZoomCenter.called)
        request = dict(document="22", report=result["report"], index=0, point=[99999,0,0])
        self.assertTrue(vent_review.locate(self.app, request)["canReturn"])
        self.cad.ZoomCenter.assert_called_once_with(tuple(result["issues"][0]["point"]),500.)
        request["previous"] = True
        self.assertFalse(vent_review.locate(self.app, request)["canReturn"])
        self.assertRaises(autocad.CadError, vent_review.locate, self.app, request)
        self.cad.ZoomPrevious.assert_called_once_with()

    def test_change_of_layout_document_or_object(self):
        result = vent_review.scan(self.app, self.raw)
        request = dict(document="22", report=result["report"], index=0)
        for key, value in (("TILEMODE",0),("CVPORT",3),("INSUNITS",0)):
            with patch.dict(self.variables,{key:value}):
                self.assertRaises(autocad.CadError, vent_review.locate,self.app, request)
        with patch.object(self.doc,"FullName","Other.dwg"):
            self.assertRaises(autocad.CadError,vent_review.locate,self.app,request)
        with patch.object(self.cad,"ActiveDocument",SimpleNamespace(HWND=555)):
            self.assertRaises(autocad.CadError,vent_review.locate,self.app,request)
        with patch.object(self.doc,"HandleToObject",side_effect=RuntimeError()):
            self.assertRaises(autocad.CadError,vent_review.locate,self.app,request)
        self.assertFalse(self.cad.ZoomCenter.called)

    def test_invalid_inputs_cannot_trigger_read_or_zoom(self):
        for changes in (dict(tolerance=True),dict(tolerance=float("nan")),dict(tolerance=101),
                        dict(openEnds=1),dict(wallLayer=[]),dict(scope="all")):
            self.assertRaises(ValueError,vent_review.scan,self.app,{**self.raw,**changes})
        self.capture.assert_not_called()
        result = vent_review.scan(self.app,self.raw)
        for index in (-1,1,True,"0"):
            self.assertRaises(ValueError,vent_review.locate,self.app,
                              dict(document="22",report=result["report"],index=index))
        self.assertFalse(self.cad.ZoomCenter.called)

    def test_results_expire(self):
        with patch("vent_review.time.monotonic",return_value=25):
            tokens = [vent_review.scan(self.app,self.raw)["report"] for _ in range(7)]
            self.assertEqual(len(self.app.route_checks),6)
            self.assertNotIn(tokens[0],self.app.route_checks)
        with patch("vent_review.time.monotonic",return_value=1825):
            self.assertRaises(autocad.CadError,vent_review.locate,self.app,
                              dict(document="22",report=tokens[-1],index=0))
        self.assertFalse(self.cad.ZoomCenter.called)

    def test_no_geometry_is_not_a_pass(self):
        self.data["paths"] = []
        self.assertRaises(autocad.CadError,vent_review.scan,self.app,self.raw)
        self.assertFalse(hasattr(self.app,"route_checks"))

    def test_clean_report_and_unit_warning(self):
        self.variables["INSUNITS"]=0
        self.data["paths"]=self.data["paths"][:1]
        result=vent_review.scan(self.app,self.raw)
        self.assertFalse(result["issues"])
        self.assertTrue(result["warnings"])
        self.assertRaises(ValueError,vent_review.locate,self.app,
                          dict(document="22",report=result["report"],index=0))
