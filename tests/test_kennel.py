"""Reconcile published H3 results independently of the temporary run directory."""

import tempfile
import unittest
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength import kennel_view as view
from strength.adventure import grid_policy as ruler
from strength.adventure import kennel_geometry as space
from strength.adventure import kennel_report as report
from strength.adventure.chapter_trials import save


def read(name):
    return report.read(report.PUBLIC / name)


def convert(raw):
    return [
        {k: int(v) if v.lstrip("-").isdigit() and k not in ("path", "weight") else v for k, v in r.items()}
        for r in raw
    ]


def select(arms, **where):
    return [r for r in arms if all(str(r[k]) == str(v) for k, v in where.items())]


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = report.public()
        cls.raw = convert(read("contact.csv.gz"))
        cls.tree = convert(read("tree.csv.gz"))

    def test_scope(self):
        self.assertFalse(self.proof["rankEligible"] or self.proof["scoresWritten"])
        self.assertEqual(self.proof["primary"], "square")
        self.assertEqual(len(self.proof["geometry"]), 80)
        self.assertTrue(all(not t["quarantined"] for t in self.proof["geometry"].values()))
        self.assertEqual(len({report.subject(t) for t in self.raw if t["arm"] == "ordinary"}), 79)
        self.assertEqual(sum(t["extended"] for t in self.tree), 50)

    def test_boundaries(self):
        for a in self.raw + self.tree + convert(read("attempts.csv")):
            self.assertEqual(a["freed"], a["hand"] + a["chains"])
            self.assertLessEqual(a["freed"], 3)
            self.assertEqual(a["free"], int(a["freed"] > 0))
            self.assertEqual(sum(a[k] for k in ("fight", "control", "open", "back", "down")), 1)
            if a["fight"]:
                self.assertEqual(a["investigate"], a["combatAt"] + 12)
                self.assertEqual(a["end"], a["investigate"])
                self.assertIn(a["called"], range(1, 5))
            else:
                self.assertEqual((a["called"], a["investigate"]), (0, ""))
            if a["breaks"]:
                self.assertGreaterEqual(a["pulls"], 2)
            if a["guardKilled"]:
                self.assertEqual(a["arm"], "literal")

    def test_witness_and_causality(self):
        r = select(self.raw, grid="square", arm="bond")
        self.assertEqual(Counter(t["keeper"] for t in r), {"watch-a": 2, "watch-b": 25, "": 36})
        self.assertEqual({t["seed"] for t in r if t["breaks"]}, {119221014})
        self.assertEqual(sum(t["breaks"] for t in r), 4)
        self.assertFalse(any(t["breaks"] and not t["hand"] for t in r))
        for tag, id in (("keeperA", "watch-a"), ("keeperB", "watch-b")):
            self.assertTrue(all(x["keeper"] in ("", id) for x in select(self.raw, arm=tag)))
        ref = {report.subject(t): t for t in select(self.raw, arm="ordinary")}
        self.assertEqual(sum(x["free"] for x in ref.values() if x["grid"] == "square"), 40)
        self.assertTrue(all(x["oldRelease"] == x["free"] and not x["provoked"] for x in ref.values()))
        self.assertTrue(
            all(
                x["free"] == ref[report.subject(x)]["free"]
                for x in select(self.raw, arm="bond", grid="square")
            )
        )

    def test_probabilities(self):
        m = defaultdict(F)
        for t in self.tree:
            p = F(t["weight"])
            self.assertGreater(p, 0)
            m[t["arm"], report.subject(t)] += p
        self.assertEqual(set(m.values()), {F(1)})
        out = read("expected.csv")
        (e,) = select(out, grid="square", arm="bond")
        self.assertEqual(F(e["breaks"]), F(2352, 1000))
        self.assertEqual(F(e["new"]), F(63, 100))
        self.assertEqual(F(e["new"]) + F(e["already"]), F(e["breaks"]))
        for q in out:
            self.assertEqual(F(q["free"]), F(q["new"]) + (40 if q["grid"] == "square" else 14))
        (alt,) = select(out, grid="alternating", arm="bond")
        self.assertEqual(F(alt["new"]), F(42, 100))

    def test_handling_and_quiet(self):
        checks = convert(read("attempts.csv"))
        pairs = defaultdict(list)
        for a in checks:
            pairs[report.subject(a)].append(a)
        self.assertEqual(len(pairs), 29)
        for couple in pairs.values():
            self.assertEqual(sorted(q["quell"] for q in couple), [0, 1])
            self.assertEqual(sum(q["hypothetical"] for q in couple), 1)
            self.assertEqual(len({q["atCheck"] for q in couple}), 1)
            self.assertEqual(sum(F(q["chance"]) for q in couple), 1)
            for q in couple:
                expected = F(q["bonus"] + 6, 20) ** 2
                self.assertEqual(F(q["chance"]), expected if q["quell"] else 1 - expected)
        self.assertEqual(sum(F(t["chance"]) for t in select(checks, grid="square", quell=1)), F(1537, 400))

    def test_must_not_borrow_future_vacancy(self):
        (x,) = select(read("vacancies.csv"), arm="wait")
        self.assertEqual((x["person"], x["at"], x["round"]), ("rogue", "10286", "8"))
        record = {
            "q": {"grid": "square"},
            "contact": {
                "party": [
                    {"id": "cleric", "point": [10, 12]},
                    {"id": "rogue", "point": [9, 12]},
                    {"id": "warlock", "point": [9, 13]},
                ],
                "guards": [
                    {"id": "watch-a", "point": [12, 14]},
                    {"id": "watch-b", "point": [13, 15]},
                    {"id": "watch-chief", "point": [16, 16]},
                ],
                "operation": {
                    "log": [
                        {
                            "type": "move",
                            "round": 1,
                            "id": "cleric",
                            "why": "occupy",
                            "at": 3,
                            "budget": 30,
                            "start": [10, 12],
                            "end": [9, 12],
                            "paid": 5,
                            "path": [{"point": [9, 12], "step": 5}],
                        }
                    ],
                    "fatal": {"rogue": {"index": 1, "point": [9, 12], "at": 4}},
                },
            },
        }
        with self.assertRaisesRegex(ruler.RangeConflict, "occupied"):
            space.geometry("square", None, record)

    def test_investigation_is_not_extra_enemies(self):
        calls = convert(read("visitors.csv"))
        self.assertEqual(len(calls), 54)
        self.assertEqual(
            Counter(q["called"] for q in select(calls, grid="square")), {1: 8, 2: 6, 3: 13, 4: 13}
        )
        for q in calls:
            self.assertEqual(q["fromH6Remaining"] + q["called"], 5)
            self.assertEqual(q["fromH8Missing"], max(0, q["called"] - 2))
            self.assertEqual(q["fromH7Missing"], max(0, q["called"] - 3))

    def test_rebuild(self):
        summary, weighted = report.totals(self.raw, self.tree)
        pairs, hist = report.pairs(self.raw)
        with tempfile.TemporaryDirectory() as root:
            for name, rows in (
                ("summary", summary),
                ("expected", weighted),
                ("paired", pairs),
                ("history", hist),
                ("visitors", report.funding(self.raw)),
            ):
                save(Path(root), name, rows)
                self.assertEqual(
                    (Path(root) / (name + ".csv")).read_bytes(),
                    (report.PUBLIC / (name + ".csv")).read_bytes(),
                )
        self.assertEqual(view.PAGE.read_bytes(), view.render())
