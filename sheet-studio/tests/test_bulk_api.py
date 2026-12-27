"""Service boundary for batch signer edits. No AutoCAD or persistent storage."""

import copy
import unittest
from unittest.mock import Mock, patch

import autocad
import server


class BulkApiTests(unittest.TestCase):
    def setUp(self):
        storage = Mock()
        storage.read.side_effect = lambda name, default: default
        self.studio = server.Studio(storage, "http://localhost")
        draft = copy.deepcopy(self.studio.state["stamp"])
        draft["people"][0].update(role="ГИП", name="Иванова", signature="И.", date="12.26")
        draft["fields"].update(object="Корпус", section="ОВ", stage="Р")
        self.studio.save(dict(draft, revision=self.studio.state["revision"]))
        storage.write.reset_mock()
        self.before = copy.deepcopy(self.studio.state)
        self.request = {"document": "128", "handles": ["BA", "A1"],
                        "stamp": copy.deepcopy(self.before["stamp"])}
        operation = patch.object(autocad, "bulk_people")
        self.bulk = operation.start()
        self.addCleanup(operation.stop)
        self.bulk.return_value = {"count": 2, "handles": ["BA", "A1"]}

    def tearDown(self):
        self.assertEqual(self.studio.state, self.before)
        self.studio.storage.write.assert_not_called()
        self.assertFalse(self.studio.cad_lock.locked())

    def test_selected_fields_and_sheet_order_reach_cad_with_validated_stamp(self):
        fields = ["code", "object", "section", "organization", "stage"]
        self.request["stamp"]["unexpected"] = "Discard this client-only key"
        result = self.studio.apply_people({**self.request, "fields": fields})
        self.bulk.assert_called_once_with(["BA", "A1"], "128", self.before["stamp"], fields=fields)
        self.assertEqual(result, {"count": 2, "handles": ["BA", "A1"]})

    def test_omitting_fields_updates_only_signers(self):
        self.studio.apply_people(self.request)
        self.bulk.assert_called_once_with(["BA", "A1"], "128", self.before["stamp"], fields=[])

    def test_new_mode_requires_preview_and_valid_field_selection(self):
        edit = dict(self.request, columns=["name"], skipEmpty=True)
        self.studio.apply_people(edit, preview=True)
        self.bulk.assert_called_once_with(["BA", "A1"], "128", self.before["stamp"], fields=[],
                                         columns=["name"], skip_empty=True, preview=True)
        self.bulk.reset_mock()
        for changed in ({}, {"review":1}, {"review":""}, {"columns":[]}, {"columns":["number"]},
                        {"columns":["name","name"]}, {"columns":[{}]}, {"skipEmpty":1}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                self.studio.apply_people({**edit, **changed})
        self.bulk.assert_not_called()
        self.studio.apply_people({**edit, "review":"a"*64})
        self.assertEqual(self.bulk.call_args.kwargs["review"], "a"*64)

    def test_target_identity_is_passed_through_to_cad(self):
        targets = {"BA": {"form": 3, "stampHandle": "ADA"}, "A1": {"form": 5, "stampHandle": "27B"}}
        self.studio.apply_people({**self.request, "targets": targets})
        self.bulk.assert_called_once_with(["BA", "A1"], "128", self.before["stamp"], fields=[], targets=targets)

    def test_incomplete_or_invalid_targets_are_rejected(self):
        target = {"form": 3, "stampHandle": "FF"}
        invalid = [None, [], {}, {"BA": target}, {"ZZ": target, "A1": target}]
        invalid.extend({"BA": target, "A1": row} for row in (
            None, {}, {**target, "form": 6}, {**target, "form": "3"}, {**target, "stampHandle": " "},
            {**target, "stampHandle": 123}))
        for targets in invalid:
            with self.subTest(targets=targets), self.assertRaises(ValueError):
                self.studio.apply_people({**self.request, "targets": targets})
        self.bulk.assert_not_called()

    def test_bad_document_handles_fields_or_stamp_never_reach_cad(self):
        for key, values in {
            "document": [None, 128, "", "-128", "１２８", "12 8"],
            "handles": [None, "BA", [], [""], [1], ["BA", "BA"], [str(i) for i in range(501)]],
            "fields": [None, "stage", ["people"], ["title"], ["number"], ["total"], ["stage", "id"]],
            "stamp": [None, [], {}, {**self.request["stamp"], "people": []}],
        }.items():
            for value in values:
                with self.subTest(key=key, example=str(value)[:32]), self.assertRaises(ValueError):
                    self.studio.apply_people({**self.request, key: value})
        self.bulk.assert_not_called()

    def test_wrong_id_and_outdated_values_are_rejected(self):
        for change in ("id", "name", "stage"):
            request = copy.deepcopy(self.request)
            stamp = request["stamp"]
            if change == "id":
                stamp["id"] = "foreign"
            elif change == "name":
                stamp["people"][0]["name"] = "Петров"
            else:
                stamp["fields"]["stage"] = "П"
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "изменились"):
                self.studio.apply_people(request)
        self.bulk.assert_not_called()

    def test_busy_rejects_without_waiting_or_releasing_another_call(self):
        lock = Mock()
        lock.acquire.return_value = False
        with patch.object(self.studio, "cad_lock", lock), self.assertRaises(autocad.CadBusy):
            self.studio.apply_people(self.request)
        lock.acquire.assert_called_once_with(timeout=0)
        lock.release.assert_not_called()
        self.bulk.assert_not_called()

    def test_failed_cad_operation_releases_lock_for_next_request(self):
        def fail(*args, **kwargs):
            self.assertTrue(self.studio.cad_lock.locked())
            raise autocad.CadError("Лист изменился")

        self.bulk.side_effect = fail
        with self.assertRaisesRegex(autocad.CadError, "Лист изменился"):
            self.studio.apply_people(self.request)
        self.bulk.side_effect = None
        self.assertEqual(self.studio.apply_people(self.request), self.bulk.return_value)
        self.assertEqual(self.bulk.call_count, 2)
