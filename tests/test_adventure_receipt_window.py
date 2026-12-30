"""The same F2 award can have different living people, costs and finish times."""

import json
import unittest
from copy import deepcopy

from strength.adventure import grid_policy as grid
from strength.adventure import receipt_report as study


class Hall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = study.archive.restore(study.PUBLIC, "4A")
        cls.cases = {
            (r["input"]["seed"], r["input"]["control"], r["input"]["duty"]): r
            for r in cls.base[2]
            if r["input"]["mode"] == "square"
        }

    def row(self, seed, control=True, duty="relief"):
        item = self.cases[seed, control, duty]
        return item["input"], item["observation"]

    def test_entire_paired_batch(self):
        data = study.render(*self.base)
        self.assertEqual(set(data), {p.name for p in study.PUBLIC.iterdir()})
        for name, b in data.items():
            self.assertEqual(
                study.sha(b), study.sha((study.PUBLIC / name).read_bytes())
            )
        v = json.loads(data["summary.json"])
        self.assertEqual((v["runs"], v["continued"], v["watches"]), (8192, 80, 364))
        self.assertEqual(v["grid"], {"primary": "square", "quarantined": {}})
        self.assertFalse(v["rankEligible"])

    def test_assignment_precedes_gift(self):
        for seed, holder in [(76001824, "Wizard"), (78672032, "Warlock")]:
            q, r = self.row(seed)
            a = study.result(q, r)
            self.assertEqual((a["item"], a["recipient"]), (10, holder))
            self.assertEqual(study.result(*self.row(seed, True, "fixed"))["item"], 0)
            altered = deepcopy(r)
            next(e for e in altered["events"] if e["kind"] == "assignment")[
                "appointed"
            ] = "Rogue"
            with self.assertRaisesRegex(ValueError, "role"):
                study.audit.battle(q, altered)
            altered = deepcopy(r)
            altered["witnesses"] = []
            with self.assertRaisesRegex(ValueError, "witness"):
                study.audit.battle(q, altered)

    def test_stable_is_not_yet_an_active_recipient(self):
        q, r = self.row(78672018)
        self.assertEqual(
            (study.result(q, r)["task"], study.result(q, r)["taskHigh"]), (90, 100)
        )
        hour = r["watches"][1]
        self.assertEqual(
            (hour["outcome"], hour["end"] - hour["start"]), ("unobserved", 3600)
        )
        full = r["watches"][3]
        self.assertEqual(
            (full["outcome"], full["end"] - full["start"]), ("received", 3605)
        )
        forged = deepcopy(full)
        forged["condition"] = "hour"
        with self.assertRaises(ValueError):
            study.audit.continuation(q, r, forged)
        with self.assertRaises(ValueError):
            study.result(q, r, forged)
        self.assertEqual(study.result(q, r, full, deadline=full["end"])["task"], 90)
        self.assertEqual(
            study.result(q, r, full, deadline=full["end"], inclusive=True)["task"], 100
        )

    def test_late_and_declined_payments_remain_spent(self):
        q, r = self.row(72149823, False, "fixed")
        yes, no = r["watches"][-2:]
        paid = study.result(q, r, yes)
        late = study.result(q, r, yes, deadline=yes["start"] + 14400, inclusive=True)
        refused = study.result(q, r, no)
        self.assertEqual((paid["delay"], paid["item"], paid["alive"]), (14404, 10, 4))
        self.assertEqual(
            (late["item"], late["alive"], late["interventions"]), (0, 4, 1)
        )
        self.assertEqual(
            (refused["item"], refused["alive"], refused["interventions"]), (0, 3, 1)
        )
        other, party = self.row(72149823, False)
        delegate = study.result(other, party, party["watches"][3])
        self.assertEqual(
            (
                delegate["delay"],
                delegate["interventions"],
                delegate["alive"],
                delegate["item"],
            ),
            (7200, 0, 3, 10),
        )
        with self.assertRaises(ValueError):
            study.result(other, party, yes)

    def test_crossing_control_never_moves_the_clock_back(self):
        for seed, second in [(96012107, 85), (96012156, 61)]:
            self.assertEqual(study.result(*self.row(seed))["at"], second)
            q, r = self.row(seed, True, "walls")
            self.assertEqual(study.result(q, r, r["watches"][3])["status"], "blocked")
        a = study.result(*self.row(76001840, False))
        self.assertEqual((a["at"], a["end"]), (35, 41))

    def test_batch_rule_not_the_better_endpoint(self):
        q, r = self.row(76001824)
        altered = deepcopy(r)
        next(e for e in altered["events"] if e["kind"] == "crystal-gift")["contact"][0][
            "w"
        ] = 3
        with self.assertRaises(grid.RangeConflict):
            study.audit.battle(q, altered)
        with self.assertRaises(ValueError):
            study.credit(10, through=None)
        with self.assertRaises(ValueError):
            study.credit(True, through=10)
        self.assertEqual(study.credit(11, through=10), 0)
