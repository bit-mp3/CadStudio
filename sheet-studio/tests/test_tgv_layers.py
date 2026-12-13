"""Layer creation and rollback bookkeeping with in-memory AutoCAD tables."""

import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from autocad import CadError
import tgv_layers as tgv


def layer(name):
    return SimpleNamespace(Name=name, LayerOn=True, Plottable=True, Lock=False, Freeze=False,
                           Color=2, Lineweight=35, Linetype="Custom", Delete=Mock())


class Table:
    def __init__(self, *items):
        self.items = {item.Name: item for item in items}
        self.Add = Mock(side_effect=self.add)
        self.Load = Mock(side_effect=self.load)

    def __iter__(self):
        return iter(self.items.values())

    def Item(self, name):
        return self.items[name]

    def add(self, name):
        self.items[name] = layer(name)
        return self.items[name]

    def load(self, name, filename):
        self.items[name] = SimpleNamespace(Name=name, Delete=Mock())


class TgvLayerTests(unittest.TestCase):
    def setUp(self):
        self.current = layer("Основной")
        self.layers = Table(self.current)
        self.types = Table()
        self.doc = SimpleNamespace(Layers=self.layers, Linetypes=self.types, ActiveLayer=self.current,
                                   SetVariable=Mock())
        self.created = []

    def tearDown(self):
        self.assertIs(self.doc.ActiveLayer, self.current)
        self.doc.SetVariable.assert_not_called()
        for item in self.created:
            item.Delete.assert_not_called()

    def test_new_records_order_local_linetype_and_repeat(self):
        target = tgv.ensure(self.doc, self.created)
        exhaust, supply, local = self.created
        self.assertEqual((exhaust.Name, exhaust.Color, exhaust.Lineweight, exhaust.Linetype),
                         ("Вентиляция - Вытяжка", 4, 35, "Continuous"))
        self.assertEqual((supply.Name, supply.Color, supply.Lineweight, supply.Linetype),
                         ("Вентиляция - Приток", 30, 35, "Continuous"))
        self.assertEqual(target, (exhaust.Name,)*3+("CST_TGV_AXIS",))
        self.assertIs(local, self.types.Item(target.axis_type))
        self.types.Load.assert_called_once_with(target.axis_type, str(tgv.LIN_FILE))
        self.assertTrue(tgv.LIN_FILE.is_absolute())
        definition, pattern = tgv.LIN_FILE.read_text(encoding="ascii").splitlines()
        self.assertTrue(definition.startswith("*CST_TGV_AXIS,"))
        self.assertEqual(pattern, "A,5,-2,0,-2")
        extra = []
        self.assertEqual(tgv.ensure(self.doc, extra), target)
        self.assertEqual(tgv.ensure(self.doc, extra, "supply"), (supply.Name,)*3+(target.axis_type,))
        self.assertFalse(extra)
        self.assertEqual(self.layers.Add.call_count, 2)
        self.types.Load.assert_called_once()

    def test_existing_layers_keep_spelling_and_all_user_properties(self):
        outline, axis = (self.layers.add(name) for name in (tgv.EXHAUST.upper(), tgv.SUPPLY.lower()))
        axis.Lock = True
        axis.LayerOn = False
        before = [vars(item).copy() for item in (outline, axis)]
        del self.doc.Linetypes  # No need to inspect linetypes when there are no axes.
        self.assertEqual(tgv.ensure(self.doc, self.created, axes=False), (outline.Name,)*3 + ("Continuous",))
        self.assertEqual(before, [vars(outline), vars(axis)])
        self.assertFalse(self.created)
        self.layers.Add.assert_not_called()

    def test_use_existing_drawing_type_before_local_fallback(self):
        for legacy in ("Вентиляция","Для СВ","ТГВ - Тени","ТГВ - Аксонометрия","ТГВ - Переносы"):
            self.layers.add(legacy).Lock = True
        self.types.add("ГОСТ 2.303 4")
        self.types.add("CST_TGV_AXIS")
        target = tgv.ensure(self.doc, self.created)
        self.assertEqual(target.axis_type, "ГОСТ 2.303 4")
        self.assertEqual(self.created, [self.layers.Item(tgv.EXHAUST), self.layers.Item(tgv.SUPPLY)])
        self.types.Load.assert_not_called()

    def test_existing_local_type_needs_no_file(self):
        self.types.add("CST_TGV_AXIS")
        with patch.object(tgv, "LIN_FILE", Path("missing.lin")):
            target = tgv.ensure(self.doc, self.created)
        self.assertEqual(target.axis_type, "CST_TGV_AXIS")
        self.types.Load.assert_not_called()
        self.assertEqual(len(self.created), 2)

    def test_inaccessible_layer_prevents_any_edits(self):
        for air, name in tgv.SYSTEMS.items():
            for prop, value, reason in (("Lock", True, "заблокирован"), ("LayerOn", False, "выключен"),
                                        ("Freeze", True, "заморожен"), ("Plottable", False, "печать")):
                with self.subTest(name=name, flag=prop):
                    unavailable = layer(name)
                    setattr(unavailable, prop, value)
                    self.doc.Layers = Table(unavailable)
                    with self.assertRaisesRegex(CadError, name + ".*" + reason):
                        tgv.ensure(self.doc, self.created, air)
                    self.assertEqual(getattr(unavailable, prop), value)
                    self.assertFalse(self.created)
                    self.doc.Layers.Add.assert_not_called()
                    self.types.Load.assert_not_called()

    def test_failed_load_tracks_only_previously_created_objects(self):
        self.types.Load.side_effect = RuntimeError("load failed")
        with self.assertRaisesRegex(CadError, "tgv_axis.lin"):
            tgv.ensure(self.doc, self.created)
        self.assertEqual(self.created, [self.layers.Item(tgv.EXHAUST), self.layers.Item(tgv.SUPPLY)])

    def test_layer_is_tracked_before_setting_its_first_property(self):
        class InvalidLayer:
            Name = tgv.SUPPLY
            Delete = Mock()

            @property
            def Color(self):
                return 1

        self.layers.add(tgv.EXHAUST)
        axis = InvalidLayer()
        self.layers.Add.side_effect = lambda name: axis
        with self.assertRaises(CadError):
            tgv.ensure(self.doc, self.created)
        self.assertEqual(self.created, [axis])

    def test_bad_system_refused_before_lookup(self):
        for air in ("", "supply ", "air", "exhaust\n", tgv.EXHAUST, 0, None, []):
            with self.assertRaises(CadError):
                tgv.ensure(self.doc, self.created, air)
        self.assertEqual(self.created, [])
        self.layers.Add.assert_not_called()
        self.types.Load.assert_not_called()

    def test_interrupted_lookup_does_not_create_or_modify_existing_layer(self):
        broken = Mock()
        broken.Item.side_effect = RuntimeError("busy")
        self.doc.Layers = broken
        with self.assertRaises(CadError):
            tgv.ensure(self.doc, self.created)
        self.assertFalse(self.created)
        broken.Add.assert_not_called()
