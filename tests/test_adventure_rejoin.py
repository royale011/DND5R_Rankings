"""Native 2E continuations, ritual operator, same-opening changes and actual witnesses."""

import json
import lzma
import unittest
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F

from strength import rejoin_choices as page
from strength.adventure import grid_policy as grid
from strength.adventure import rejoin
from strength.adventure import rejoin_check as audit
from strength.adventure import rejoin_gala as gala
from strength.adventure import rejoin_report as study
from strength.adventure import rejoin_ritual as ritual
from strength.adventure import rejoin_stats as stats
from strength.adventure.captive_report import data


class Join(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen = rejoin.frozen()
        cls.teams = {
            (k, swap): ritual.seats.restored(x) for k, swap, x in ritual.starts()
        }
        cls.core = next(
            t for ((n, s), who), t in cls.teams.items() if n == 9 and who == "party"
        )
        cls.cases = {}
        wanted = {}
        for tag, (mod, h) in study.PROGRAMS.items():
            if tag in ("again", "field"):
                continue
            for q in mod.cases(cls.frozen):
                if q["lane"] != "square":
                    continue
                if (
                    q["seed"] not in (1, 12, 19, 20, 30, 310005, 310015, 310031)
                    and tag != "cooperate"
                ):
                    continue
                wanted[tag, study.digest(q)] = q
        with lzma.open(study.PUBLIC / study.TAPE) as f:
            for raw in f:
                tag, k, v = json.loads(raw)
                if (tag, k) not in wanted:
                    continue
                q = wanted[tag, k]
                cls.cases[tag, k] = v | {"q": q}

    def get(self, tag, **labels):
        return next(
            v
            for (g, k), v in self.cases.items()
            if g == tag and all(v["q"][x] == y for x, y in labels.items())
        )

    def test_self(self):
        x = ritual.first(self.core, "self")
        self.assertEqual(
            (x["operator"], x["chance"], x["third"] - x["after"]),
            ("cleric", F(231, 400), 1),
        )
        self.assertIsNone(ritual.first(self.core, "outside"))
        self.assertIsNone(ritual.first(self.core, "no-hands", self.core))
        for opts in ({"knowledge": False}, {"seconds": 1199}):
            self.assertIsNone(ritual.first(self.core, "self", **opts))
        for patch in ({"where": "gatehouse"}, {"hp": 0}, {"slots": (1, 1, 0, 1)}):
            self.assertIsNone(
                ritual.first(
                    self.core | {"cleric": replace(self.core["cleric"], **patch)},
                    "self",
                )
            )

    def test_physical_and_skill_help_are_distinct(self):
        x = ritual.first(self.core, "hands", ["rogue"])
        self.assertEqual(x["hands"], "rogue")
        self.assertNotIn(x["help"], ("rogue", "cleric"))
        y = self.core | {"wizard": replace(self.core["wizard"], where="other")}
        x = ritual.first(y, "hands", ["warlock"])
        self.assertEqual(
            (x["hands"], x["help"], x["chance"]), ("warlock", None, F(7, 20))
        )
        self.assertIsNone(ritual.first(y, "hands", ["wizard"]))
        self.assertIsNone(ritual.first(y, "hands", ["cleric"]))

    def test_grid(self):
        origin = self.get("joining", level=10, seed=19, white="fight")
        self.assertTrue(origin["passed"] and len(origin["halted"]) == 2)
        self.assertFalse(
            self.get("joining", level=10, seed=19, white="recover")["passed"]
        )
        record = json.loads((study.PUBLIC / "evidence.json").read_bytes())
        self.assertEqual(record["distance"], {"primary": "square", "quarantined": {}})
        with self.assertRaises(ValueError):
            grid.choose({"square": {1: origin}, "alternating": {}}, lambda *a: None)

    def test_saved_time_is_not_safety(self):
        ordinary = self.get("joining", seed=12, level=9, quietClock=False)
        layer = self.get("joining", seed=12, level=9, quietClock=True)
        self.assertEqual(
            (ordinary["stop"], ordinary["at"], ordinary["passed"]),
            ("alert", 14412, False),
        )
        self.assertEqual(layer["boundary"][0]["level"], 1)
        self.assertTrue(layer["passed"])
        forged = deepcopy(ordinary)
        forged["at"] += 6
        with self.assertRaises(ValueError):
            audit.check_care(forged)

    def test_gate(self):
        q = {"seed": 310031, "level": 10}
        interrupted = self.get("joining", **q, passKey=True)
        paid = self.get("breathing", **q, breathe=False, castSelf=True)
        rest = self.get("breathing", **q, breathe=True, castSelf=False)
        advised = self.get("coach", **q, castSelf=False)
        self.assertTrue(interrupted["passed"])
        self.assertEqual(len(interrupted["halted"]), 1)
        self.assertTrue(all(stats.record(v)["full"] for v in (paid, advised, rest)))
        self.assertEqual(len(rest["rests"]), 1)
        self.assertEqual(advised["actors"][0][2][3] - paid["actors"][0][2][3], 2)
        self.assertEqual(
            [r[5][0] for r in paid["rolls"]], [r[5][0] for r in advised["rolls"]]
        )
        self.assertEqual(
            [s["gate"] for s in advised["coaching"] if s["kind"] == "coach-used"],
            ["g31"],
        )
        missing = deepcopy(advised)
        missing["coaching"] = []
        with self.assertRaises(ValueError):
            audit.verify_support(missing)

    def test_death_saves(self):
        for seed in (1, 20):
            v = self.get("joining", level=9, seed=seed)
            self.assertFalse(
                any(
                    not x["dead"] and not x["stable"] and x["hp"] == 0
                    for x in v["final"]
                )
            )
        a = self.get("joining", level=9, seed=310015)
        self.assertEqual((a["stop"], a["key"]["holder"]), ("requested", "warlock"))
        self.assertEqual(
            [r["roll"] for r in a["treatment"] if r["kind"] == "attended"],
            [None, None, 14],
        )
        self.assertFalse(a["passed"])

    def test_no_double_payment(self):
        v = self.get("boost", seed=1, level=9, boost=4)
        audit.verify_early(v)
        bad = deepcopy(v)
        bad["payment"][4] = 2
        with self.assertRaises(ValueError):
            audit.verify_early(bad)
        bad = deepcopy(v)
        bad["final"][0]["maxHp"] -= 5
        with self.assertRaises(ValueError):
            audit.verify_early(bad)

    def test_witness(self):
        def ask(**options):
            return gala.offer(
                **(
                    {
                        "on_site": ("Bard", "Ranger"),
                        "guard": True,
                        "trigger": True,
                        "at": 7044,
                    }
                    | options
                )
            )

        self.assertEqual(ask(), ("Bard", F(4, 5)))
        self.assertEqual(ask(on_site=("Ref", "Ranger")), ("Ref", F(13, 20)))
        self.assertEqual(ask(on_site=("Ranger",)), ("Ranger", F(1, 2)))
        for patch in (
            {"alarm": True},
            {"guard": False},
            {"refused": True},
            {"trigger": False},
            {"elapsed": 150},
            {"at": 7200},
            {"on_site": ()},
        ):
            self.assertIsNone(ask(**patch))
        self.assertEqual(gala.window(7194), "ends-at-close")

    def test_checked_public_replay(self):
        counts = study.verify()
        self.assertEqual(
            (counts["joining"], counts["boost"], counts["reserve"]), (278, 1024, 360)
        )
        self.assertGreater(counts["again"], 0)
        self.assertGreater(counts["field"], 0)

    def test_preview(self):
        self.assertEqual(page.PAGE.read_bytes(), page.render())
        view = page.values()
        self.assertEqual(
            view["staff"], {"gala": 896, "ends-at-close": 224, "closed": 896}
        )
        for r in data(study.PUBLIC / "summary.csv"):
            if r["part"] == "all":
                self.assertEqual(int(r["n"]), 128)
                self.assertEqual(
                    sum(int(r[x]) for x in ("dead", "stable", "dying", "up")), 512
                )
        self.assertEqual(view["game"]["square/all/continue"]["full"], 93)
        self.assertEqual(view["game"]["square/all/continue"]["delivery"], 94)
