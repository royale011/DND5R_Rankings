"""Protect estimates against an invalid seat, an unknown endpoint or a reused gear allowance."""

import json
import unittest
from collections import Counter
from fractions import Fraction as F
from types import SimpleNamespace as Item

from strength import volunteer_choices as display
from strength.adventure import grid_policy as ruler
from strength.adventure import volunteer_balance as retest
from strength.adventure import volunteer_ledger as ledger
from strength.adventure import volunteer_mine as mine
from strength.adventure import volunteer_outcomes as exits
from strength.adventure import volunteer_packs as kits
from strength.adventure import volunteer_panel as panel
from strength.adventure import volunteer_range as firing
from strength.adventure import volunteer_read as verify
from strength.adventure import volunteer_report as first
from strength.adventure.captive_report import data
from strength.adventure.inquiry_cards import other_seats


class EntryChecks(unittest.TestCase):
    def test_initial(self):
        self.assertEqual(
            first.verify(),
            {"live": 93808, "separate": 6864, "without": 48048, "blocked": 16},
        )
        self.assertEqual(
            first.header()["rulers"], {"primary": "square", "quarantined": {}}
        )
        self.assertFalse(first.header()["rankEligible"])

    def test_independent_confirmation(self):
        self.assertEqual(retest.verify(), 1032)
        later = panel.audit_groups(retest.draw.fresh())
        prior = panel.audit_groups(ledger.base.groups.cases("fresh"))
        self.assertEqual(len({r["seed"] for r in later + prior}), 1144)
        self.assertTrue(max(r["seed"] for r in prior) >= 2**32)
        self.assertEqual({r["ordinal"] for r in later}, set(range(572)))
        self.assertRaises(ValueError, panel.audit_groups, retest.draw.fresh()[:-1])

    def test_last_chamber_and_career(self):
        self.assertTrue(exits.verify())
        rows = data(exits.PUBLIC / "steps.csv.gz")

        def group(w, g, i, rule):
            return next(
                x
                for x in rows
                if (x["scope"], x["wave"], x["batch"], x["grid"], x["index"], x["case"])
                == ("focus", w, "all", g, str(i), rule)
            )

        for w in ("range", "confirmation"):
            for m in ruler.MODES:
                cases = [
                    group(w, m, i, rule)
                    for rule in ("same", "fast", "moreHP", "ten")
                    for i in (16, 24)
                ]
                for z, o in zip(cases[::2], cases[1::2], strict=True):
                    self.assertGreater(int(z["acquired"]), int(o["acquired"]))
                    self.assertLess(int(z["delivered"]), int(o["delivered"]))
                for tag in ("climb", "walk", "normal"):
                    self.assertEqual(
                        group(w, m, 24, tag)["acquired"],
                        group(w, m, 24, "same")["acquired"],
                    )
        self.assertGreater(
            int(group("confirmation", "square", 24, "same")["droppedOnTouch"]), 0
        )

    def test_visible_landing(self):
        import lzma

        with lzma.open(first.PUBLIC / first.TAPE) as f:
            for s, _, _, routes in map(json.loads, f):
                if s == 9475610274:
                    row = next(
                        r
                        for r in routes
                        if r[0][0] == "Monk/Warrior of Mercy/XPHB"
                        and r[2:4] == ["station", "square"]
                    )
                    alt = row[4][2][2]
                    self.assertEqual(
                        (
                            alt["gate"]["target"],
                            alt["gate"]["back"],
                            alt["gate"]["met"],
                        ),
                        ([-1, -4], 1, 0),
                    )
                    self.assertEqual(
                        (alt["fork"]["rank"], alt["fork"]["waited"]), (7, 1000)
                    )
                    return
        self.fail("missing departure")

    def test_reference_custody(self):
        rows = data(first.PUBLIC / "meetings.csv")
        late = [
            x
            for x in rows
            if int(x["index"]) < 14 and x["when"] == "late" and x["grid"] == "square"
        ]
        self.assertEqual((len(late), sum(int(r["recovered"]) for r in late)), (13, 4))
        self.assertEqual(len([x for x in late if not x["office"]]), 2)
        self.assertTrue(
            all(x["court"] == "Kellen/Merias/Serafina" for x in late if not x["office"])
        )
        self.assertTrue(
            all(
                x["opponents"] == "7" and x["recipient"] in ("0", "1", "2", "3")
                for x in rows
            )
        )

    def test_only_supported_pressure(self):
        rows = data(first.PUBLIC / "supply.csv")
        a = [
            x
            for x in rows
            if x["grid"] == "square"
            and x["day"] == "colossus"
            and x["condition"] == "packs"
        ]
        self.assertEqual(sum(int(t["blocked"]) for t in a), 16)
        self.assertTrue(all(int(t["n"]) + int(t["blocked"]) == 572 for t in a))
        self.assertTrue(
            all(int(x["min"]) >= 0 for x in data(first.PUBLIC / "parties.csv"))
        )

    def test_paid_armor_and_money(self):
        record = json.loads((first.PUBLIC / "receipts.json").read_bytes())
        parties = ledger.bundles(record["deck"])
        h = next(c for c in ledger.base.groups.cases("fresh") if c[0] == 9475310028)
        pack = next(p for k, _, p in ledger.assigned(h, parties) if k[0] == "Artificer")
        self.assertFalse(ledger.orig(tuple(p.name for p in pack.equipment)))
        self.assertTrue(pack.owners())
        self.assertEqual(pack.procured, (0, 12, 0))
        self.assertEqual(pack.purchase, 240)
        self.assertEqual(pack.owners(()), None)
        self.assertEqual(len({x["identity"] for x in record["inventory"]}), 9)
        rr = next(x for x in record["inventory"] if "远程武器专家" in x["identity"])
        self.assertEqual((rr["oldStrength"], rr["ability"]), (10, 14))
        self.assertNotIn("Backpack", rr["objects"])
        self.assertIn("Dungeoneer's Pack x1", rr["objects"])
        with self.assertRaises(ValueError):
            kits.provision(tuple(p._replace(price=0) for p in pack.equipment))

    def test_movement_does_not_extend_an_ability(self):
        target = Item(card=None, hp=3)
        actor = Item(
            card=Item(far=Item(name="Pistol", reach=30, limit=90)),
            stock={"ammo": 1},
            awake=True,
            can_move=True,
        )
        game = Item(
            dist=lambda a, b: game.d,
            sight=lambda a, b, limit=100: game.d <= limit,
            d=25,
        )
        record = Counter()
        self.assertIsNone(firing.goal(game, actor, target, 5, record))
        game.d = 55
        self.assertEqual(firing.goal(game, actor, target, 5, record), 30)
        actor.stock["ammo"] = 0
        self.assertEqual(firing.goal(game, actor, target, 5, record), 5)
        self.assertEqual(firing.goal(game, actor, target, 10, record), 10)
        self.assertEqual(record, Counter(possible=2, held=1, aim=1))

    def test_tie_before_the_event(self):
        _, guide = other_seats(7)
        swift = guide._replace(swift=True)
        a = mine.route.PANEL
        self.assertEqual(mine.select((guide, swift), "mobile", a), (1,))
        self.assertEqual(mine.select((swift, guide), "mobile", a), (0,))
        v = mine.examine((guide, swift), a, 35)
        self.assertEqual(v["listedPick"], 0)
        self.assertEqual(v["mobilePick"], F(49, 100))
        self.assertEqual(v["sharedPick"], F(49, 200))
        self.assertEqual(v["listedVerified"], v["mobileVerified"])
        self.assertLess(v["mobileWait"], v["listedWait"])
        self.assertRaises(ValueError, mine.select, (guide, swift), "hindsight", a)

    def test_partial_is_capped(self):
        settled = {"count": 1, "finish": 1, "first": 3, "residual": 0}
        partial = {"count": 1, "finish": 0, "first": 2, "residual": 2}
        for n in (0, 25, 100):
            self.assertEqual(exits.mixed(settled, "station", n), 300)
            self.assertEqual(exits.mixed(partial, "station", n), 2 * n)
        self.assertRaises(ValueError, exits.mixed, partial, "station", 101)
        self.assertRaises(
            ValueError, exits.mixed, settled | {"residual": 1}, "station", 25
        )
        self.assertRaises(ValueError, exits.mixed, partial, "colossus", 25)

    def test_unauthorized_terminal(self):
        with self.assertRaises(ValueError):
            verify.details([0] * len(ledger.base.DETAIL))
        invalid = [0] * len(exits.trial.OUTPUT)
        invalid[exits.trial.OUTPUT.index("delivered")] = 1
        with self.assertRaises(ValueError):
            exits.valid(invalid)

    def test_cumulative_and_pair_order(self):
        previous = data(exits.OLD)
        h = data(exits.PUBLIC / "history.csv")
        self.assertEqual(h[: len(previous)], previous)
        self.assertEqual(sum(int(x["n"]) for x in h[len(previous) :]), 432)
        self.assertEqual(sum(int(x["opposite-up"]) for x in h[len(previous) :]), 24)

    def test_offline(self):
        self.assertEqual(display.render(), display.PAGE.read_bytes())
        self.assertEqual(len(display.payload()["values"]), 1032)
