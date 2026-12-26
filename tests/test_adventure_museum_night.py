"""Protect the actual receipt, support deadline, rope and arrest boundary."""

import json
import unittest
from copy import deepcopy

from strength.adventure import museum_egress as old
from strength.adventure import museum_flight as base
from strength.adventure import night_audit as audit
from strength.adventure import night_contact as post
from strength.adventure import night_grid as g
from strength.adventure import night_report as report
from strength.adventure import night_rope as rope
from strength.adventure import night_second as second
from strength.adventure import night_watch as watch
from strength.adventure import ruling_seat as team
from strength.adventure.captive_report import data


def crew():
    source = json.loads((old.PUBLIC / "evidence.json").read_bytes())
    return source["roles"], source["spell"]


class Path(unittest.TestCase):
    def test_scoped(self):
        self.assertEqual(g.VENT.resolve("climb"), (10, ()))
        self.assertEqual(g.VENT.resolve("fly"), (None, ()))
        self.assertEqual(g.LITERAL.resolve("fly"), (10, ()))
        self.assertEqual(g.MAZE.resolve("fly"), (None, ("expelled-after-crossing",)))
        self.assertEqual(g.WARD.resolve("touch")[1], ("ring",))
        self.assertNotEqual(g.TILES.resolve("fly"), g.TILES.resolve("walk"))
        with self.assertRaises(ValueError):
            g.VENT.resolve("assume")

    def test_no_per_event_fallback(self):
        self.assertEqual(g.qualification(), watch.roster())
        self.assertEqual(g.qualification()["primary"], "square")
        batch = {m: g.paths() for m in g.grid.MODES}
        batch["square"]["ramp"] = g.OUTSIDE[:-1]
        alt = g.grid.choose(batch, g.grid_audit)
        self.assertEqual(alt["primary"], "alternating")
        batch["alternating"]["ramp"] = g.OUTSIDE[:-1]
        with self.assertRaises(g.grid.RangeConflict):
            g.grid.choose(batch, g.grid_audit)

    def test_supply(self):
        cards, spell = crew()
        q = team.launch(team.candidates()[0], 0, False, cards, spell)
        prep = q["expedition"]["prep"]

        def rig(**opts):
            return rope.rope(q, 0, cards, prep, **opts)

        self.assertEqual(rig()["balance"], 0)
        self.assertEqual(rig()["feet"], 130)
        self.assertEqual(rig(count=4)["status"], "unaffordable")
        self.assertEqual(rig(count=2)["status"], "short")
        self.assertEqual(rig(length=25)["status"], "short")
        self.assertEqual(rig(catch=False)["status"], "anchor")
        self.assertEqual(sum(a[-1] for a in rope.descent(0, False)), 190)

    def test_every_guard_only_once(self):
        for i in range(32):
            info = watch.muster(42, i, 10, False, ward=True, busy=("V9-1", "V9-2"))
            chosen = [k for _, _, _, moves in info for k, *rest in moves]
            self.assertEqual(len(set(chosen)), 6)
            self.assertEqual(len(chosen), 6)
            self.assertFalse(set(chosen) & set(watch.ACTIVE))
            self.assertTrue(all(watch.START[m[0]][2] == 0 for m in info[0][3]))
        self.assertEqual(watch.moves("V9-2", True, False)[0][-1], "open")
        self.assertGreater(len(watch.moves("V9-1", False, False)), 1)

    def test_intervention(self):
        for alt in (False, True):
            cells, cost = post.detour(alt, True, (1 if alt else -1, 6, 2), True)
            self.assertNotIn(g.POST, cells)
            self.assertLessEqual(cost, 60)
            self.assertTrue(
                all(
                    x["arrival"] is None or x["arrival"] > 1
                    for x in post.check({}, alt, True, 1, 2)
                )
            )


class Choices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards, _ = crew()
        cls.q = team.candidates()[0]

    def run_case(self, n, **opts):
        return second.trial(self.q, n, self.cards, False, climbs=64, **opts)

    def test_door(self):
        candidates = [i for i in range(128) if self.run_case(i)["broke"]]
        self.assertEqual(len(candidates), 14)
        count = 0
        for i in candidates:
            after = self.run_case(i)
            self.assertEqual(
                base.contest(self.q, i, self.cards, "avoid")["stop"], "held-at-door"
            )
            if after["hasEgg"]:
                count += 1
                self.assertEqual(
                    self.run_case(i, opened=False)["stop"], "needs-next-action"
                )
                self.assertEqual(
                    self.run_case(i, regular=False)["stop"], "needs-next-action"
                )
                self.assertTrue(
                    any(e[1] == "take-after-escape" for e in after["events"])
                )
        self.assertTrue(count)

    def test_failed_check_is_not_a_closed_branch(self):
        v = self.run_case(80)
        self.assertEqual((v["attempts"], v["stop"]), (2, "street"))
        self.assertTrue(any(e[1] == "wall-grab" for e in v["events"]))
        self.assertEqual(
            self.run_case(80, inspire="climb")["stop"], "caught-descending"
        )
        self.assertEqual(
            self.run_case(80, inspire="climb", pace="ledge")["stop"], "street"
        )

    def test_first_failed_roll_only(self):
        for i in range(128):
            faded = self.run_case(i, inspire="first", granted=3406)
            active = self.run_case(i, inspire="first")
            self.assertEqual(faded["stop"], self.run_case(i)["stop"])
            self.assertFalse(any(e[1] == "inspire" for e in faded["events"]))
            spent = [e for e in active["events"] if e[1] == "inspire"]
            self.assertLessEqual(len(spent), 1)
            for t, _, scope, face, mod, dc, d6, passed in spent:
                self.assertLess(face + mod, dc)
                self.assertEqual(passed, face + mod + d6 >= dc)


class Ledger(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = report.verify()
        cls.rows = data(report.PUBLIC / "results.csv.gz")
        cls.fragments = data(report.PUBLIC / "bodies.csv.gz")
        cards, spell = crew()
        cls.examples = {}
        for (tag, q), r in zip(report.issues(cards, spell), cls.rows, strict=True):
            label = (
                r["response"] if r["response"] in ("submitted", "contested") else tag
            )
            if tag == "encourage" and not q["expedition"]["song"]["roll"]:
                continue
            if tag == "pet" and not q["expedition"]["owlDie"]:
                continue
            if label not in cls.examples:
                cls.examples[label] = (
                    tag,
                    q,
                    json.loads(cls.fragments[int(r["body"])]["payload"]) | {"q": q},
                )
            if len(cls.examples) >= 9:
                break

    def test_coverage(self):
        self.assertEqual(len(self.rows), sum(report.NUMBERS.values()))
        self.assertEqual(len(self.rows), 8784)
        for arm, expected in [
            ("none", 311),
            ("grasp", 451),
            ("first", 429),
            ("climb", 312),
            ("wing", 359),
            ("pet", 386),
        ]:
            rows = [
                r
                for r in data(report.PUBLIC / "openings.csv")
                if r["plan"] == arm and r["mode"] == "square"
            ]
            self.assertEqual(len(rows), 8)
            self.assertEqual(sum(int(r["handoff"]) for r in rows), expected)

    def test_gift_and_deadline(self):
        for label in ("encourage", "pet"):
            tag, q, r = self.examples[label]
            v = deepcopy(r)
            v["song" if label == "pet" else "gift"]["spent"] = None
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                audit.proof(q, v, tag)

    def test_surrender_is_not_a_grapple(self):
        for label, expected in [("submitted", 0), ("contested", None)]:
            tag, q, v = self.examples[label]
            self.assertEqual(v["award"]["free"], expected)
            v = deepcopy(v)
            v["award"]["free"] = 25
            with self.assertRaises(ValueError):
                audit.proof(q, v, tag)

    def test_missing_or_stolen_egg(self):
        for label in ("withdraw", "recall"):
            tag, q, v = self.examples[label]
            self.assertEqual(v["award"]["total"], 25)
            self.assertEqual(len(v["pulses"]), 9)
            v = deepcopy(v)
            v["stone"]["holder"] = "owl"
            with self.assertRaises(ValueError):
                audit.proof(q, v, tag)

    def test_physical_exit(self):
        tag, q, v = self.examples["nearby"]
        self.assertEqual(v["gate"]["study"]["book"]["holder"], "examined")
        for what in (
            "missing-knot",
            "wrong-holder",
            "short-rest",
            "transport",
            "object",
        ):
            r = deepcopy(v)
            if what == "missing-knot":
                r["night"]["knotCount"] = 2
            if what == "wrong-holder":
                r["stone"]["holder"] = "two"
            if what == "short-rest":
                r["gate"]["study"]["used"] = False
            if what == "transport":
                r["transitions"].remove(
                    next(u for u in r["transitions"] if u[2] == "night-step")
                )
            if what == "object":
                r["transitions"].remove(
                    next(u for u in r["transitions"] if u[2] == "receipt")
                )
            with self.subTest(what=what), self.assertRaises(ValueError):
                audit.proof(q, r, tag)


if __name__ == "__main__":
    unittest.main()
