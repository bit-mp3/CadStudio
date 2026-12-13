"""AutoCAD 2027 drops the implied pick after a filtered ActiveX Select."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from autocad import CadError
from geometry_tools import select_preserving_pickfirst


class PickfirstTests(unittest.TestCase):
    def pick(self, *handles):
        self.doc.PickfirstSelectionSet = SimpleNamespace(
            Count=len(handles), Item=lambda i: SimpleNamespace(Handle=handles[i]))

    def setUp(self):
        self.doc = SimpleNamespace(HWND=45, GetVariable={"CVPORT":2,"CMDNAMES":""}.__getitem__)
        self.doc.Application = SimpleNamespace(ActiveDocument=self.doc)
        self.doc.SendCommand = Mock(side_effect=lambda cmd:self.pick("A3","B2"))
        self.group = SimpleNamespace(Select=Mock(side_effect=lambda mode:self.pick()))
        self.pick("B2","A3")

    def test_native_selection_cleared(self):
        select_preserving_pickfirst(self.doc,self.group,5)
        self.doc.SendCommand.assert_called_once()
        command = self.doc.SendCommand.call_args.args[0]
        self.assertIn('"B2" "A3"',command)
        self.assertIn("sssetfirst",command)

    def test_user_new_selection_wins(self):
        self.group.Select.side_effect=lambda mode:self.pick("FF")
        select_preserving_pickfirst(self.doc,self.group,5)
        self.doc.SendCommand.assert_not_called()
        self.assertEqual(self.doc.PickfirstSelectionSet.Item(0).Handle,"FF")

    def test_no_input_on_command_or_drawing_change(self):
        for key in ["command","document"]:
            self.setUp()
            if key=="command":
                self.doc.GetVariable={"CVPORT":2,"CMDNAMES":"PLINE"}.__getitem__
            else:
                self.doc.Application.ActiveDocument=SimpleNamespace(HWND=67)
            with self.assertRaises(CadError):
                select_preserving_pickfirst(self.doc,self.group,5)
            self.doc.SendCommand.assert_not_called()

    def test_reject_invalid_handles_and_incomplete_restoration(self):
        self.pick('no"')
        with self.assertRaises(CadError):
            select_preserving_pickfirst(self.doc,self.group,5)
        self.doc.SendCommand.assert_not_called()
        self.pick("AA")
        with self.assertRaises(CadError):
            select_preserving_pickfirst(self.doc,self.group,5)
