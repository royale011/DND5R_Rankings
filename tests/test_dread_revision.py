"""Dread's free grant is a mutually exclusive loadout, tested independently at each level."""

import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.function import dread_revision as dr
from strength.reproduction.observations import FIELDS, key, read, verify_bundle
from strength.storage import PUBLIC


class DreadRevisionTests(unittest.TestCase):
    def test_paid_alternative_and_distance_limits(self):
        doc = read(dr.RAW)
        self.assertEqual(dr.check(doc), {lv: [0.5, 0.5] for lv in range(6, 17)})
        for trial in (0, 1, 12):
            data = deepcopy(doc)
            own = data["trials"][trial]["results"][0]["seats"]["candidate"]
            own["costs"] = {"Misty Step/free/2": 512}
            with self.assertRaises(ValueError):
                dr.check(data)
        data = deepcopy(doc)
        data["trials"][1]["results"].pop()
        with self.assertRaises(ValueError):
            dr.check(data)

    def test_advance_only_original_checkpoint(self):
        raw = PUBLIC / "inputs/physical-v1"
        base = verify_bundle(raw)
        with TemporaryDirectory() as tmp:
            work = Path(tmp) / "amended"
            data = verify_bundle(dr.patched(raw, work))
            self.assertEqual(
                {f for f, h in data["files"].items() if base["files"][f] != h},
                {f"function-{lv:02}.gz" for lv in dr.LEVELS},
            )
            for level in dr.LEVELS:
                name = f"function-{level:02}.gz"
                before = read(raw / name)
                fields = before[key(1, dr.NAME, "standard")][1]
                i = FIELDS.index((10, 0, 0))
                self.assertEqual(fields[i], [0, 0])
                fields[i] = [0.5, 0.5]
                self.assertEqual(before, read(work / name))
            with self.assertRaises(ValueError):
                dr.patched(work, work / "twice")
            self.assertEqual(verify_bundle(raw), base)
