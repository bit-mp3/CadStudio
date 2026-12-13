"""Guard ambiguous sheets, moves, and silent ActiveX failures."""
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
from contextlib import nullcontext
import autocad
from stamp import new_stamp
from test_bulk import Table, sheet
from test_frame_regression import objects, paper, framed_sheet


class StampSafety(unittest.TestCase):
    def setUp(self):
        self.stamp = new_stamp()
        self.stamp["fields"].update(object="Другой", title="План вентиляции")
        self.table = Table(3, "01")
        self.table.Height, self.table.Width = 55, 185
        self.table.Delete = Mock()
        self.table.pos = [95, 10]
        self.table.GetBoundingBox = lambda: ((*self.table.pos,0), (self.table.pos[0]+185,self.table.pos[1]+55,0))
        def move(a, b):
            self.table.pos = [x + z - y for x,y,z in zip(self.table.pos,a,b)]
        self.table.Move = Mock(side_effect=move)
        self.layout = paper()
        self.layout.Block = objects(self.table)
        self.doc = Mock(HWND=123, Name="ОВ.dwg", ActiveLayout=self.layout, ReadOnly=False)
        self.doc.Layers.Item.side_effect = lambda name: SimpleNamespace(Lock=name=="Locked")
        self.enterContext(patch.object(autocad, "document",return_value=nullcontext(self.doc)))
        self.enterContext(patch.object(autocad, "xyz",side_effect=lambda x,y:(x,y,0)))
        self.enterContext(patch.object(autocad, "cad_call", side_effect=lambda op, **kw: op()))
        self.add = self.enterContext(patch.object(autocad,"make_table"))

    def place(self,content="stamp"):
        return autocad.apply(self.stamp,"current","123:A1","123",content=content)

    def test_move_existing_to_corner_without_recreating(self):
        self.place()
        self.assertEqual(self.table.pos, [107,5])
        self.assertFalse(self.add.called or self.table.Delete.called)

    def test_failed_edit_rolls_back_position_and_values(self):
        old = self.table.text.copy()
        def fail(t):
            if len(t.writes)==2:
                raise RuntimeError("simulated write failure")
        self.table.after_write = fail
        with self.assertRaises(autocad.CadError):
            self.place()
        self.assertEqual(self.table.text,old)
        self.assertEqual(self.table.pos,[95,10])

    def test_silent_refusal_rolls_back(self):
        old = self.table.text.copy()
        setter = self.table.SetText
        self.table.SetText = lambda r,c,t: None if (r,c)==(0,6) else setter(r,c,t)
        with self.assertRaises(autocad.CadError):
            self.place()
        self.assertEqual(self.table.text,old)
        self.assertEqual(self.table.pos,[95,10])

    def test_ambiguity_stops_read_inherit_and_automatic_replace(self):
        self.layout.Block = objects(self.table,Table(3,"02"))
        for op in [autocad.read_stamp,lambda:autocad.preceding_stamp(self.doc,self.layout),self.place]:
            with self.subTest(op=op),self.assertRaises(autocad.CadError):
                op()
        self.assertFalse(self.table.writes or self.table.Delete.called)

    def test_unsupported_table_is_not_replaced(self):
        self.table.Rows=12
        self.stamp["form"]=4
        with self.assertRaises(autocad.CadError):
            self.place()
        self.assertFalse(self.table.Delete.called or self.add.called)

    def test_locked_stamp_stops_combined_change_before_frame_replacement(self):
        self.table.Layer="Locked"
        frame=framed_sheet(self.doc)
        frame.Delete=Mock()
        self.layout.Block=objects(frame,self.table)
        with patch.object(autocad,"prepare_frame",return_value=(Mock(),None,"A4",True)) as prepare:
            with self.assertRaises(autocad.CadError):
                self.place("frame_stamp")
        self.assertFalse(prepare.called or frame.Delete.called or self.table.Delete.called)

    def test_duplicate_frames_stop_automatic_change(self):
        self.layout.Block=objects(framed_sheet(self.doc), framed_sheet(self.doc))
        with self.assertRaises(autocad.CadError):
            self.place()
        self.add.assert_not_called()

