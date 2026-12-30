"""Regression evidence for a failed check, one paid reaction and a single shaft line."""

import json
import lzma
import sys
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from strength.adventure.validation import digest

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "docs/work-notes/rope-20261230"
LAB = ROOT / "tools/adventure_assignment"


def read(k):
    return json.loads(lzma.decompress((WORK / (k + ".json.xz")).read_bytes()))


class Wall(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(sys.modules))
        self.enterContext(
            patch.object(
                sys,
                "path",
                [str(LAB / n) for n in ("rope", "flight", "discovery")]
                + [str(LAB), *sys.path],
            )
        )
        import wall_evidence

        self.observer = wall_evidence
        self.visits = {(j, g): (s, q) for j, i, g, s, q in read("support-visits")}

    def test_pair(self):
        for g in ("square", "alternating"):
            s, q = self.visits[238, g]
            self.observer.grant(s)
            for arm, members in (
                ("none", 0),
                ("flash", 14),
                ("die", 14),
                ("team", 15),
                ("teamBard", 15),
            ):
                row = q["ordinary-" + arm]
                self.assertEqual(row["receipt"][1][4], members)
                self.observer.details(s, row, 3620410238, g)
            a = [
                x for x in q["ordinary-flash"]["extra"] if x[3] == "wall" and x[4] == 3
            ]
            self.assertFalse(a[0][11][0][2])
            self.assertEqual(a[0][13], [])
            self.assertEqual(a[1][13], [["flash", 1, 3, 2, 5, 10]])
            self.assertEqual([e[15] for e in a], [6, 16])
            c = q["ordinary-team"]
            self.assertEqual(
                [(e[4], e[15]) for e in c["extra"] if e[3] == "wall" and e[13]],
                [(3, 15), (2, 15)],
            )
            self.assertEqual(c["extra"][-1][4][1][0], 2)
            self.assertEqual(q["ordinary-teamBard"]["extra"][-1][4][1][0], 3)

    def test_invalid_payments(self):
        s, q = self.visits[238, "square"]
        for field, new in [(2, False), (3, 0), (5, 31), (6, False), (1, False)]:
            r = deepcopy(q["ordinary-flash"])
            step = next(x for x in r["extra"] if x[3] == "wall" and x[13])
            step[11][0][field] = new
            with self.assertRaises(ValueError):
                self.observer.details(s, r, 3620410238, "square")
        for mode in ("die", "flash"):
            r = deepcopy(q["ordinary-" + mode])
            step = next(x for x in r["extra"] if x[3] == "wall" and x[13])
            step[13].clear()
            with self.assertRaises(ValueError):
                self.observer.details(s, r, 3620410238, "square")
        r = deepcopy(q["ordinary-die"])
        r["extra"][-1][4][3][3] = s["opening"][3][3]
        with self.assertRaises(ValueError):
            self.observer.details(s, r, 3620410238, "square")
        bad = deepcopy(s)
        bad["grantsAfter"][0] += 1
        with self.assertRaises(ValueError):
            self.observer.grant(bad)

    def test_reserved_is_not_used(self):
        rows = {(j, g): (s, q) for j, i, g, s, q in read("rope-visits")}
        for g in ("square", "alternating"):
            s, v = rows[362, g]
            self.assertEqual(s["reason"], "independent")
            self.assertEqual(v["ordinary-none"]["receipt"], v["field-none"]["receipt"])
            a, b = [v[k + "-none"]["receipt"] for k in ("ordinary", "carrier")]
            self.assertEqual((a[0][4], b[0][4]), (1, 1))
            self.assertEqual((a[0][6], b[0][6]), (0, 2 if g == "square" else 1))
            self.assertEqual(
                next(e for e in v["carrier-none"]["extra"] if e[3] == "use")[4:7],
                [1, 1, 1],
            )
            self.assertEqual(
                [
                    rows[349, g][1][k + "-none"]["receipt"][0][4]
                    for k in ("ordinary", "carrier")
                ],
                [0, 0],
            )
        self.assertEqual(rows[125, "square"][1]["carrier-none"]["receipt"][1][4], 15)

    def test_d10_is_not_ten_more_openings(self):
        data = json.loads((WORK / "first-die.json").read_bytes())
        self.assertFalse(data["eligible"])
        for m in ("square", "alternating"):
            for arm, success in (
                ("die", 5),
                ("flashFirst", 10),
                ("team", 5),
                ("teamBard", 10),
            ):
                r = [
                    item
                    for item in data["records"]
                    if item[:2] == [m, "ordinary-" + arm]
                ]
                self.assertEqual([x[2] for x in r], list(range(1, 11)))
                self.assertEqual(sum(x[4] for x in r), success)
                self.assertEqual(sum(x[3] for x in r), 5)

    def test_recompute_sets(self):
        count = 0
        for phase in ("support", "rope", "flight"):
            table = read(phase)
            self.assertFalse(table["eligible"])
            values = read(phase + "-pairs")
            self.assertEqual(digest(values), table["proof"])
            buckets = {}
            for j, i, grid, cohort, reason, options in values:
                for arm, z in options.items():
                    count += 1
                    self.assertEqual(z["safe"] + z["dead"] + z["open"], 4)
                    for batch in (str(1 + j // 286), "all"):
                        buckets.setdefault(
                            (cohort, grid, batch, arm), Counter()
                        ).update(z)
            self.assertEqual(
                buckets, {tuple(x[:-1]): Counter(x[-1]) for x in table["summary"]}
            )
            if phase == "rope":
                for group, g, before, after, life, dead in [
                    ("first", "square", 70, 76, 268, 27),
                    ("first", "alternating", 71, 76, 270, 24),
                    ("second", "square", 61, 65, 232, 27),
                    ("second", "alternating", 61, 63, 226, 30),
                ]:
                    a, b = [
                        buckets[group, g, "all", tag + "-none"]
                        for tag in ("ordinary", "carrier")
                    ]
                    self.assertEqual(
                        (a["delivered"], b["delivered"], b["safe"], b["dead"]),
                        (before, after, life, dead),
                    )
        self.assertEqual(count, 7744)
