"""The two spells and the potential exposure table must not imply a safe route."""

import json
import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength.adventure import backup_paths as study
from strength.adventure import grid_policy as grid


class Paths(unittest.TestCase):
    def test_scope_and_approach(self):
        meta = study.verify()
        self.assertFalse(meta["rankEligible"])
        self.assertEqual((meta["seeds"], meta["spells"]), (64, 512))
        self.assertEqual(meta["grid"], {"primary": "square", "quarantined": {}})
        self.assertTrue(any(k.endswith("/monster/458") for k in meta["sources"]))

    def test_distinct_forms_and_payment(self):
        q = next(study.study.groups())[-1]
        rows = json.loads((study.PUBLIC / "casts.json").read_bytes())[0][-1]
        invis, owl = rows[:2]
        self.assertEqual(invis["prior"], owl["prior"])
        seen = [
            study.verify_cast(r, job, "square")
            for job, r in zip(q[:2], rows[:2], strict=True)
        ]
        self.assertEqual([v["stealth"] for v in seen], [10, 5])
        self.assertEqual([v["levelFourPlus"] for v in seen], [5, 4])
        for key in ("identity", "cost", "cover", "timing", "trip"):
            z = deepcopy(owl)
            if key == "identity":
                z["cast"]["form"] = "Giant Owl"
            elif key == "cost":
                z["after"] = z["before"]
            elif key == "cover":
                z["original"]["cover"] = None
            elif key == "timing":
                z["told"]["at"] -= 6
            else:
                z["route"].pop(-3)
            with self.assertRaises(grid.RangeConflict if key == "trip" else ValueError):
                study.verify_cast(z, q[1], "square")

    def test_noticed_vs_able_to_act(self):
        self.assertEqual(study.hide(10, 1), F(4, 5))
        self.assertEqual(study.hide(5, 1), F(11, 20))
        self.assertEqual(study.hide(5, 3), 1 - F(9, 20) ** 3)
        self.assertEqual(
            study.initiative("plain", "plain"),
            {"creatures": F(247, 400), "tie": F(17, 400), "owl": F(17, 50)},
        )
        for a in ("plain", "advantage", "disadvantage"):
            for b in ("plain", "advantage", "disadvantage"):
                self.assertEqual(sum(study.initiative(a, b).values()), 1)
        for mode in grid.MODES:
            v = study.potential(mode)
            self.assertEqual(len(v), 24)
            for row in v:
                self.assertIsNone(row["delivery"])
                self.assertIs(
                    row["visibleToAtLeastOne"],
                    {"screened": False, "exposed": True, "unknown": None}[row["cover"]],
                )
                self.assertEqual(
                    row["temporaryHPLostIfCaught"],
                    1 if row["cover"] == "exposed" else None,
                )
