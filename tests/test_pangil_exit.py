from collections import Counter
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import pangil_clash as play
from strength.adventure import pangil_exit as after
from strength.adventure.captive_report import data


class Screen(TestCase):
    def test_space_concentration_and_recast(self):
        for m in play.grid.MODES:
            for cap in (3, 5):
                crew = play.Fight(
                    m,
                    64,
                    "none",
                    potent=False,
                    stance=play.base.Stand(1),
                    stun=False,
                    breath=True,
                    study=True,
                    covered=cap,
                    intervene="watch",
                )
                crew.round = 1
                self.assertFalse(crew.screen(2))
                crew.hunters()
                self.assertTrue(crew.screen(2))
                self.assertFalse(crew.screen(2))
                self.assertEqual(crew.slots["Wizard"][4], 1)
                crew.hunters()
                self.assertEqual(crew.boss.hp, 100 - 10 * (5 - cap))
                crew.damage(2, crew.team[2].hp)
                self.assertFalse(crew.wall)
                crew.team[2].heal(9)
                crew.round += 1
                self.assertTrue(crew.screen(2))
                self.assertEqual(crew.slots["Wizard"][4], 0)
                crew.damage(2, 9)
                self.assertFalse(crew.wall)
                self.assertFalse(crew.screen(2))
                self.assertEqual(crew.counter["breaks"], 2)

    def test_seed_and_timing(self):
        for option in ("watch", "revive", "reviveDirect", "wall", "split"):
            for seed in play.base.SEEDS[:12]:
                encounter, row = after.trace("square", seed, "none", option)
                self.assertEqual(
                    row, play.simulate("square", seed, "none", play.SCENES[option])
                )
                self.assertLessEqual(row["breaks"], row["walls"])
                if not row["cleared"]:
                    self.assertRaises(ValueError, after.continue_turn, encounter, "sky")
                    continue
                before = (
                    encounter.boss.hp,
                    encounter.boss.failed,
                    encounter.wall,
                    [*encounter.reactions],
                    [*encounter.slots["Wizard"]],
                    set(encounter.swallowed),
                )
                one = after.continue_turn(encounter, "appeal")
                after.continue_turn(encounter, "door")
                after.continue_turn(encounter, "cease")
                self.assertEqual(one, after.continue_turn(encounter, "appeal"))
                self.assertEqual(
                    before,
                    (
                        encounter.boss.hp,
                        encounter.boss.failed,
                        encounter.wall,
                        encounter.reactions,
                        encounter.slots["Wizard"],
                        encounter.swallowed,
                    ),
                )

    def test_each_cause(self):
        counts = Counter()
        for seed in play.base.SEEDS:
            _, a = after.trace("square", seed, "none", "wall")
            _, b = after.trace("square", seed, "none", "split")
            if b["cleared"] and not a["cleared"]:
                counts["split"] += 1
                counts["stopped"] += int(b["fell"] and not a["fell"])
            if a["cleared"] and not b["cleared"]:
                counts["wall"] += 1
        self.assertEqual(counts, {"wall": 29, "split": 32, "stopped": 29})

    def test_tables(self):
        after.build()
        rows = data(after.PUBLIC / "flight.csv")
        by = {}
        for q in rows:
            self.assertEqual(
                sum(int(q[k]) for k in ("settled", "unknown", "dead")), int(q["n"])
            )
            self.assertEqual(
                sum(int(q[k]) for k in ("safe", "flew", "transport")), int(q["settled"])
            )
            self.assertLessEqual(int(q["protected"]), int(q["fell"]))
            if q["policy"] != "door" or q["replaced"] == "Wizard":
                self.assertEqual(int(q["transport"]), 0)
            by[q["mode"], q["case"], q["policy"], q["batch"], q["replaced"]] = q
        for p in data(after.PUBLIC / "early.csv.gz"):
            q = by[p["mode"], p["case"], p["policy"], p["batch"], "none"]
            v = by[p["mode"], p["case"], p["policy"], p["batch"], p["removed"]]
            for t, f in ((q, "known"), (v, "control")):
                self.assertEqual(
                    F(p[f]),
                    (
                        int(t["settled"])
                        + F(p["earlyShare"]) * (int(t["cleared"]) - int(t["settled"]))
                    )
                    / (2 * int(t["n"])),
                )
            self.assertLessEqual(F(p["minimum"]), F(p["observed"]))
            self.assertLessEqual(F(p["observed"]), F(p["maximum"]))
            self.assertEqual(p["rankEligible"], "False")
