"""Time and supplies conditional on a successful expedition, never an NPC survival rate."""

import csv
import json
import unittest
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import frozen_journey as trip
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/frozen-journey-20261218"


class Journey(unittest.TestCase):
    def test_paces_disease_and_skis(self):
        for feet, maximum in [(30, 30), (25, 30), (20, 24), (15, 12), (10, 6), (5, 6)]:
            self.assertEqual(trip.speed(feet, "fast", True)[0], maximum)
        self.assertEqual(trip.speed(30, "fast", True), (30, -1))
        self.assertEqual(trip.speed(30, "slow", False), (18, 1))
        with self.assertRaises(ValueError):
            trip.speed(20, "fast", False)
        with self.assertRaises(ValueError):
            trip.speed(0, "slow", True)
        with self.assertRaises(ValueError):
            trip.timeline(4, delay=-1)

    def test_dc15_then_dc20_only_one_scout_each_day(self):
        for mod in (2, 4, 5, 7):
            for edge in (-1, 0, 1):

                def below(target, mod=mod, edge=edge):
                    x = F(target - mod - 1, 20)
                    return x * x if edge > 0 else 1 - (1 - x) ** 2 if edge < 0 else x

                fail, trail, direct = trip.scout(mod, edge)
                self.assertEqual(fail, below(15))
                self.assertEqual(trail, below(20) - below(15))
                self.assertEqual(direct, 1 - below(20))
        self.assertEqual(trip.scout(4, 0), (F(1, 2), F(1, 4), F(1, 4)))
        self.assertEqual(trip.scout(4, -1)[0], F(3, 4))
        self.assertEqual(trip.scout(4, 1)[0], F(1, 4))
        with self.assertRaises(ValueError):
            trip.scout(4, 0, "free help")

    def test_bonus_window(self):
        # A failed 14 can reach 20 with a 6. A passed 15 cannot spend
        # inspiration to get the faster route. Guidance can apply earlier.
        self.assertEqual(trip.scout(4, 0, "inspiration")[2], F(1, 4) + F(1, 120))
        self.assertEqual(trip.scout(4, 0, "guidance")[2], F(3, 8))
        for label, rate in [("inspiration", F(27, 40)), ("guidance", F(5, 8))]:
            result = trip.readout(4, "normal", support=label)
            self.assertAlmostEqual(result["by30"], float(1 - (1 - rate) ** 2))

    def test_calendar_and_finite_observation(self):
        timing, dead, unresolved, pre, back = trip.timeline(4)
        self.assertEqual((pre, back), (10, 9))
        self.assertEqual((dead, unresolved), (0, F(1, 2**32)))
        for t in range(29, 61):
            self.assertEqual(timing[t, 9], F(1, 2 ** (t - 28)))
        self.assertEqual(trip.readout(4, "normal")["by30"], 0.75)
        self.assertEqual(trip.readout(4, "normal", delay=1)["by30"], 0.5)
        self.assertEqual(trip.readout(4, "normal", extra_return=2)["by30"], 0)
        self.assertEqual(trip.readout(4, "normal", ice=True)["first"], 41)
        self.assertAlmostEqual(trip.readout(4, "normal")["anyOut"], 1 - 0.7**9)
        # Fast arrival on day seven leaves 8/3 hours for tracking.
        fast = trip.timeline(4, pace="fast", skis=True)[0]
        self.assertEqual(fast[25, 7], F(3, 8))
        self.assertEqual(trip.readout(4, pace="fast", skis=True, moving=True)["by30"], 0.822021484375)

    def test_onset_and_actual_cure_clock(self):
        x = trip.readout(4, "normal", infected=True)
        self.assertAlmostEqual(x["by30"], 0.48125)
        self.assertGreater(x["meanBy60"], 30)
        self.assertGreater(x["lostToDisease"], 0)
        for mode in ({}, {"infected": True}, {"ice": True, "infected": True}):
            distribution, lost, unobserved, _, _ = trip.timeline(7, **mode)
            self.assertEqual(sum(distribution.values()) + lost + unobserved, 1)
        self.assertEqual(trip.requirement(20, 79), dict(pounds=1, casts=1, packages=1))
        self.assertEqual(trip.requirement(20, 50), dict(pounds=30, casts=8, packages=15))
        self.assertEqual(trip.requirement(20, 80)["casts"], 0)
        with self.assertRaises(ValueError):
            trip.requirement(4, -5)

    def test_native_payments_and_rebuild(self):
        with TemporaryDirectory() as scratch:
            d = Path(scratch) / "work"
            self.assertEqual(trip.run(d), 104)
            for p in DATA.iterdir():
                self.assertEqual(p.read_bytes(), (d / p.name).read_bytes(), p.name)
        raw = json.loads((DATA / "audit.json").read_bytes())
        self.assertFalse(raw["rankEligible"])
        study = raw["measure"]["rows"]
        self.assertTrue(
            any(
                x["pick"].startswith("Druid:") and not x["material"] and x["staff"] and x["served"] == 8
                for x in study
            )
        )
        self.assertTrue(
            all(x["served"] == 0 for x in study if not x["material"] and not (x["staff"] and x["held"]))
        )
        with (DATA / "stock.csv").open(encoding="utf-8-sig") as f:
            pool = [
                r
                for r in csv.DictReader(f)
                if r["role"] == "Wizard" and r["condition"] == "normal" and r["supply"] == "intact"
            ]
        self.assertEqual(
            {r["fourth"]: (int(r["personDays"]), float(r["enough"])) for r in pool},
            {"Bard": (79, 0.5), "Ref": (80, 0.75)},
        )
        self.assertTrue(all(float(r["withOnePersonDay"]) == 0.75 for r in pool))
