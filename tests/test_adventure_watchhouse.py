"""Run the public replay contract with real 1C entrances and both sets of geometry."""

import json
import lzma
import unittest
from copy import deepcopy
from dataclasses import replace

from strength import watchhouse_choices as view
from strength.adventure import grid_policy as grid
from strength.adventure import watchhouse_audit as audit
from strength.adventure import watchhouse_batch as batch
from strength.adventure import watchhouse_board as board
from strength.adventure import watchhouse_escort as escort
from strength.adventure import watchhouse_report as report
from strength.adventure import watchhouse_rules as rules
from strength.adventure import watchhouse_scene as sim
from strength.adventure import watchhouse_street as street
from strength.adventure.validation import digest


class Pursuit(unittest.TestCase):
    def test_action_and_signal(self):
        see = rules.Contact(True, True, False, False, False)
        self.assertEqual(see.decide(), "grapple")
        self.assertEqual(replace(see, in_reach=False).decide(), "approach")
        self.assertEqual(replace(see, hand=False).decide(), "cover")
        self.assertEqual(replace(see, action=False).decide(), "cover")
        helping = replace(see, ally_holds=True)
        self.assertEqual(helping.decide(), "cover")
        self.assertEqual(replace(helping, resistance_seen=True).decide(), "subdue")
        self.assertEqual(
            replace(helping, resistance_seen=True).decide(force=False), "cover"
        )
        self.assertEqual(
            replace(helping, resistance_seen=True).decide(assist=False), "grapple"
        )

    def test_eligibility_and_transfer_are_distinct(self):
        grab = rules.Contact(True, False, True, False, True)
        self.assertFalse(grab.eligible)
        for who in (replace(grab, yielded=True), replace(grab, incapacitated=True)):
            self.assertTrue(who.eligible)
            self.assertEqual(who.decide(), "secure")
            self.assertEqual(replace(who, in_reach=False).decide(), "approach")
            self.assertEqual(replace(who, controls=False).decide(), "cover")

    def test_hit(self):
        self.assertEqual(rules.melee(3, 2, nonlethal=True), (1, False))
        self.assertEqual(rules.melee(3, 30, nonlethal=True), (1, True))
        self.assertEqual(rules.melee(3, 4, nonlethal=False), (0, False))

    def test_paid_posts(self):
        self.assertEqual(board.check_grid(), {"primary": "square", "quarantined": {}})
        for alt in (False, True):
            shifts = board.assignment(29122310, 35, alt, "V8-1", 0)
            s = shifts["V11-1"]
            self.assertEqual([r[1] for r in s["paid"]], [60, 35])
            self.assertTrue(all(r[2] == "dash" for r in s["paid"]))
            self.assertEqual(len({r["stop"] for r in shifts.values()}), 3)
            self.assertEqual(shifts["V8-1"]["paid"][0][2], "open")
            self.assertEqual(s["arrive"], 7506 + 6 * (s["wave"] + 2))

    def test_chase_visibility(self):
        self.assertTrue(street.screen(34, 40, 42, "turn"))
        self.assertFalse(street.screen(34, 40, 42, "end"))
        self.assertFalse(street.screen(34, 40, 42, "lane"))
        self.assertTrue(street.screen(71, 73, 78, "lane"))
        self.assertFalse(street.screen(71, 73, 78, "end"))
        self.assertFalse(street.screen(72, 73, 78, "turn"))

    @classmethod
    def setUpClass(cls):
        cls.cards = batch.party()
        cls.cases = {}
        for plan, alt, q, i, s, v in batch.gate.groups(cls.cards):
            if (
                q["seed"] == 29122310
                and i in (1, 35, 61, 67, 76)
                and not alt
                and plan == "grasp"
            ):
                cls.cases[i] = q, s, v
                if len(cls.cases) == 5:
                    break

    def play(self, n, strategy="relief"):
        q, s, _v = self.cases[n]
        x = sim.run(
            q["seed"], n, False, s, "grasp", self.cards, rules.VARIANTS[strategy]
        )
        audit.incident((q["seed"], n, "square", "grasp"), x, rules.VARIANTS[strategy])
        return x

    def test_five_feet_above_ground(self):
        x = self.play(1)
        self.assertEqual(audit.initial(x)[7], (-1, 6, 1))
        self.assertEqual(x["end"] % 6, 0)
        self.assertFalse(
            any(e[1] == "strike" and e[0] == x["start"] for e in x["steps"])
        )

    def test_one_hp_is_not_loss_of_consciousness(self):
        x = self.play(35)
        y = self.play(35, "cure")
        self.assertEqual((x["hp"], x["stop"], x["heals"]), (1, "edge", 0))
        self.assertEqual((y["hp"], y["stop"], y["heals"]), (1, "knocked-out", 2))
        self.assertIsNone(escort.carry(x, False))
        self.assertTrue(escort.carry(y, False))

    def test_healing_can_also_work(self):
        x = self.play(76)
        y = self.play(76, "cure")
        self.assertEqual(x["stop"], "knocked-out")
        self.assertEqual((y["hp"], y["stop"], y["heals"]), (6, "edge", 2))
        wrong = deepcopy(y)
        next(z for z in wrong["steps"] if z[1] == "heal")[3] += 1
        with self.assertRaises(ValueError):
            audit.incident(
                (29122310, 76, "square", "grasp"), wrong, rules.VARIANTS["cure"]
            )

    def test_pick_and_transport(self):
        x = self.play(76)
        r = escort.carry(x, False)
        self.assertEqual(r["take"][1][0], r["drop"] + 6)
        self.assertEqual(r["take"][2][0], r["drop"] + 12)
        self.assertLess(r["toggle"], r["unlock"])
        self.assertLess(r["unlock"], r["street"])
        long = escort.carry(x, False, station=600)
        self.assertEqual(r["street"], long["street"])
        self.assertEqual(long["intake"] - r["intake"], 192)
        audit.march("square", "escort", r)
        t, a, b, c = r["legs"][0]
        r["legs"][0] = (t, a, b, c - 5)
        with self.assertRaises(grid.RangeConflict):
            audit.march("square", "escort", r)

    def test_voluntary_handover(self):
        r = escort.carry(self.play(76, "yield"), False)
        self.assertIsNone(r["drop"])
        self.assertEqual(r["take"][2][1], "accept")

    def test_window_with_a_reacquired_view(self):
        x = self.play(67)
        outcomes = []
        for p in ("turn", "end", "lane"):
            r = street.play(29122310, 67, False, x, self.cards["Ranger"], p)
            self.assertEqual(x["end"], r["release"])
            report.check_road("square", None, (street.path(x), r))
            outcomes.append(r["stop"])
        self.assertEqual(outcomes, ["clear", "runner-stopped", "runner-stopped"])

    def test_guard_cannot_enter_the_same_room_twice(self):
        q, _s, _ = self.cases[61]
        x = self.play(61, "cure")
        r = street.play(q["seed"], 61, False, x, self.cards["Ranger"], "lane")
        rows = batch.ledger.orders(x, False)[0]
        front = [e[3] for e in rows if e[2] == "predators-guard" and e[1] == "walk"]
        rest = [e[3] for e in r["ticks"] if e[1] == "predators-guard"]
        self.assertEqual(front[-1], "rim")
        self.assertEqual((front + rest).count("rim"), 1)

    def test_opening_groups(self):
        d = view.values()
        t = d["square/grasp/all/relief"]
        self.assertEqual(
            [
                t[k]
                for k in (
                    "entries",
                    "original",
                    "afterHold",
                    "back",
                    "newLoss",
                    "delivery",
                    "down",
                    "separate",
                    "desk",
                )
            ],
            [610, 202, 175, 39, 11, 580, 30, 22, 8],
        )
        self.assertEqual([t[k] for k in ("turn", "lane", "end")], [400, 365, 304])
        self.assertEqual(
            [
                d["square/grasp/all/" + k]["delivery"]
                for k in ("cure", "witness", "witness-cure", "ordinal", "ordinal-cure")
            ],
            [591, 585, 592, 575, 589],
        )
        self.assertEqual(d["square/grasp/all/late"]["delivery"], 582)
        self.assertEqual(d["alternating/grasp/all/relief"]["delivery"], 516)
        self.assertEqual(view.PAGE.read_bytes(), view.render())

    def test_receipt_cannot_be_exchanged(self):
        key, _k, _, x, pair = next(batch.trials(self.cards))
        with lzma.open(report.PUBLIC / report.FILE, "rb") as f:
            tag, h, r = json.loads(next(f))
        q = pair["Ref"]
        self.assertEqual((tag, h), ("duty-" + key[3], digest(q)))
        audit.receipt(key[3], x, q, r)
        r["award"]["free"] = 25
        with self.assertRaises(ValueError):
            audit.receipt(key[3], x, q, r)


if __name__ == "__main__":
    unittest.main()
