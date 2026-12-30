"""One more spell must be usable, paid and sustained. Neither a pickup nor an exit alone delivers both pieces."""

import gzip
import json
import sys
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from strength.adventure.validation import digest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "tools/adventure_assignment"
ART = ROOT / "docs/work-notes/flight-20261230"


def read(name):
    path = ART / name
    return json.loads(
        gzip.decompress(path.read_bytes())
        if name.endswith(".gz")
        else path.read_bytes()
    )


class Flight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = read("outcomes.json")
        cls.raw = read("events.json.gz")
        cls.metrics = read("matched.json.gz")
        cls.rows = {
            (j, z["grid"]): (case[0], z, lines)
            for phase, j, i, n, case, a, b in cls.raw
            for z, lines in (a, b)
        }
        cls.summary = {
            (s, g, b, a): Counter(v) for s, g, b, a, v in cls.index["counts"]
        }

    def setUp(self):
        self.enterContext(patch.dict(sys.modules))
        self.enterContext(
            patch.object(
                sys,
                "path",
                [str(BASE / "flight"), str(BASE / "discovery"), str(BASE), *sys.path],
            )
        )
        import audit_flight

        self.checker = audit_flight

    def test_independent_validation(self):
        self.assertFalse(self.index["eligible"])
        self.assertEqual(
            (digest(self.raw), digest(self.metrics)),
            (self.index["data"], self.index["decisions"]),
        )
        group, cases = self.checker.rollup(self.raw)
        self.assertEqual(group, self.index["counts"])
        self.assertEqual(cases, self.metrics)
        self.assertEqual(sum(len(x[-1]) for x in cases), 963)
        self.assertEqual(len(self.rows), 162)
        old = read_panel()
        self.assertTrue(
            all((j in old) == (stage != "other") for stage, j, *_ in self.raw)
        )
        self.assertEqual(
            Counter(v[0] for v in self.raw), Counter(example=1, repeat=6, other=74)
        )
        self.assertEqual(len({j for s, j, *_ in self.raw}), 81)

    def fail(self, j, route, fn, g="square"):
        seed, s, lines = self.rows[j, g]
        self.checker.audit(seed, s, route, lines[route])
        item = deepcopy(lines[route])
        fn(item)
        self.assertNotEqual(lines[route], item)
        with self.assertRaises(ValueError):
            self.checker.audit(seed, s, route, item)

    def test_no_free_flight(self):
        from lift import funding

        actor = SimpleNamespace(i=2, slots=[1, 0, 1, 0, 0])
        self.assertFalse(funding(actor, 3, [2, 3]))
        self.assertTrue(funding(actor, 3, [1, 3]))
        self.assertFalse(funding(actor, 4, [1, 3]))
        self.fail(238, "lift", lambda t: t["log"][0][5].append(1))
        self.fail(238, "lift", lambda t: t["log"][0][7].__setitem__(2, 3))
        self.fail(238, "lift", lambda t: t["receipt"][5][1].pop(0))
        self.fail(238, "lift", lambda t: t["receipt"][5][1][0].__setitem__(3, 4))
        self.fail(238, "lift", lambda t: t["receipt"][5][1][0].__setitem__(1, 2))
        self.fail(238, "lift", lambda t: t["receipt"][5][1][1].__setitem__(0, 132))
        self.fail(238, "lift", lambda t: t["receipt"][5][2][1][0].__setitem__(2, 3))

    def test_loss_must_propagate(self):
        def remove(t, what):
            t["log"].remove(next(x for x in t["log"] if x[2] == what))

        self.fail(28, "lift", lambda t: remove(t, "check"))
        self.fail(
            28,
            "lift",
            lambda t: next(e for e in t["log"] if e[2] == "check").__setitem__(6, True),
        )
        self.fail(
            28,
            "lift",
            lambda t: next(e for e in t["log"] if e[2] == "check").__setitem__(4, 10),
        )
        self.fail(141, "lift", lambda t: remove(t, "fall"), "alternating")
        self.fail(141, "lift", lambda t: remove(t, "end"), "alternating")
        self.fail(
            141,
            "lift",
            lambda t: next(e for e in t["log"] if e[2] == "fall").__setitem__(7, 0),
            "alternating",
        )
        self.fail(
            238,
            "lift",
            lambda t: next(e for e in t["log"] if e[2] == "move" and e[3] == 1)[
                4
            ].__setitem__(2, True),
        )
        self.fail(
            238,
            "lift",
            lambda t: next(e for e in t["log"] if e[2] == "die").__setitem__(4, 20),
        )
        self.fail(267, "lift", lambda t: remove(t, "recoverPiece"))
        self.fail(
            238,
            "lift",
            lambda t: next(
                e for e in t["log"] if e[2] == "move" and e[3] == 2 and e[6]
            ).__setitem__(6, 0),
        )

    def test_exit_and_party_are_not_the_same_result(self):
        for g, caster in [("square", 38), ("alternating", 23)]:
            seed, s, lines = self.rows[238, g]
            self.assertNotIn("dual", lines)
            v = {k: self.checker.audit(seed, s, k, r) for k, r in lines.items()}
            self.assertEqual(
                (
                    v["fast"]["delivered"],
                    v["ground"]["delivered"],
                    v["lift"]["delivered"],
                ),
                (0, 1, 1),
            )
            self.assertEqual(
                (
                    v["ground"]["runnerExit"],
                    v["lift"]["runnerExit"],
                    v["lift"]["providerExit"],
                ),
                (6, 2, 5),
            )
            self.assertEqual(
                (v["ground"]["safe"], v["ground"]["open"], v["ground"]["dead"]),
                (2, 2, 0),
            )
            self.assertEqual(
                (v["lift"]["safe"], v["lift"]["open"], v["lift"]["dead"]), (3, 0, 1)
            )
            self.assertEqual(lines["lift"]["terminal"][1][1], caster)
            self.assertEqual(v["lift"]["paid"], 2)
            self.assertEqual(v["lift"]["checks"], 0)
            self.assertEqual(v["self"]["runnerExit"], 5)
            self.assertEqual(v["selfPriorLine"]["runnerExit"], 6)
            self.assertEqual(v["self"]["providerExit"], 2)
            self.assertEqual(v["selfPriorLine"]["safe"], 2)

    def test_joint_attribution(self):
        for g, a, b, c, d in (("square", 58, 10, 5, 1), ("alternating", 57, 9, 6, 2)):
            pattern = self.summary["other", g, "all", "deliveryPatterns"]
            self.assertEqual(pattern, Counter({"111": a, "101": b, "011": c, "100": d}))
            self.assertEqual(pattern["001"], 0)
            self.assertEqual(sum(pattern.values()), 74)
            for k in ("fast", "ground", "lift", "self"):
                self.assertEqual(self.summary["other", g, "all", k]["n"], 74)

    def test_signed_comparisons(self):
        for g, win, up, down, m, carrier in (
            ("square", 73, 5, 1, 62, 59),
            ("alternating", 72, 6, 2, 61, 60),
        ):

            def get(name, g=g):
                return self.summary["other", g, "all", name]

            self.assertEqual(
                (get("ground")["delivered"], get("lift")["delivered"]), (63, win)
            )
            self.assertEqual(
                (
                    get("fast-lift")["delivered.more"],
                    get("fast-lift")["delivered.less"],
                ),
                (up, down),
            )
            self.assertEqual(get("lift")["providerSafe"], carrier)
            self.assertEqual(get("lift")["bothWithDelivery"], 59)
            self.assertEqual(
                get("lift")["end.incapacitated"] + get("lift")["end.save"], 13
            )
            self.assertEqual(get("lift-dual")["n"], m)
            self.assertEqual(
                get("lift-dual")["delivered.more"] + get("lift-dual")["delivered.less"],
                0,
            )
            for p in self.checker.CORE:
                self.assertEqual(
                    get(p),
                    self.summary["other", g, "1", p] + self.summary["other", g, "2", p],
                )
                self.assertEqual(
                    get(p)["safe"] + get(p)["dead"] + get(p)["open"], 4 * get(p)["n"]
                )
            for p in ("lift", "dual"):
                a = self.rows[533, g][2]
                self.assertEqual(a[p]["receipt"], a[p + "Plain"]["receipt"])


def read_panel():
    return {
        j
        for j, i in json.loads(
            (ROOT / "docs/work-notes/discovery-20261230/coverage.json").read_bytes()
        )["sampled"]
    }
