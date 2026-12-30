"""A route supplied as a control is not earned reconnaissance."""

import csv
import json
import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength.adventure import attempt_briefing as study
from strength.adventure import grid_policy as grid


class Briefing(unittest.TestCase):
    def test_replay(self):
        proof = study.verify()
        self.assertEqual(proof["condition"], "supplied-route-only")
        self.assertFalse(proof["rankEligible"])
        self.assertEqual(proof["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(proof["draws"]["episodes"], 1536)
        self.assertEqual(
            proof["original"], {"withoutRoute": 3840, "ifTwo": 46, "ifOne": 4}
        )
        with (study.PUBLIC / "bounds.csv").open(encoding="utf-8-sig") as src:
            groups = list(csv.DictReader(src))
        self.assertEqual(len(groups), 8)
        for row in groups:
            self.assertEqual(
                int(row["n"]), 128 if row["panel"] == "replication" else 64
            )
            if row["order"] == "pair":
                self.assertEqual(row["delivered"], row["refDelivered"])
                self.assertEqual(row["unknown"], row["refUnknown"])
            else:
                self.assertLess(F(row["low"]), 0)
                self.assertGreater(F(row["high"]), 0)
                self.assertEqual(
                    [
                        int(row[k])
                        for k in ("delivered", "unknown", "refDelivered", "refUnknown")
                    ],
                    (
                        [33, 80, 1, 85]
                        if row["panel"] == "replication"
                        else [22, 32, 2, 40]
                    ),
                )

    def test_changed_entry(self):
        data = study.store.restore(study.PUBLIC)
        m, ref, kind, _, jobs = next(study.groups())
        q = jobs[0]
        group = data[study.identifier(m, ref, kind)]
        study.check(m, q, group[0], ref, kind)
        for field in ("destination", "source", "payment", "pilot"):
            with self.subTest(field=field), self.assertRaises(
                grid.RangeConflict if field == "destination" else ValueError
            ):
                r = deepcopy(group[0])
                if field == "destination":
                    r["travel"][0][5] += 5
                elif field == "source":
                    r["knowledge"]["source"] = 40000
                elif field == "payment":
                    r["paid"].pop()
                else:
                    r["battle"]["pilot"] = "wizard"
                study.check(m, q, r, ref, kind)

    def test_remaining_slot_is_not_a_free_rest(self):
        records = json.loads((study.PUBLIC / "party.json").read_bytes())
        self.assertEqual(len(records["hours"]), 50)
        for _, reading in records["hours"]:
            self.assertFalse(reading["offered"])
            self.assertEqual(sum(reading["slots"][3:]) + 1, sum(reading["after"][3:]))
        for sample in records["roles"].values():
            self.assertEqual(sample["begin"], sample["after"])
            self.assertIn("Dimension Door", sample["begin"][2]["prepared"])
            self.assertNotIn("Arcane Eye", sample["begin"][2]["prepared"])
