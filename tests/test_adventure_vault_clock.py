"""Actual knowledge, off-turn payment, conditional and independent openings in 2E."""

import json
import lzma
import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength import vault_choices as page
from strength.adventure import grid_policy as grid
from strength.adventure import rejoin
from strength.adventure import vault_checks as audit
from strength.adventure import vault_odds as math
from strength.adventure import vault_report as report
from strength.adventure import vault_results as stats
from strength.adventure import vault_west as west
from strength.adventure.captive_report import data


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.focus = {}
        inputs = rejoin.frozen()
        qmap = {}
        for tag in (
            "shields",
            "notice",
            "ready",
            "moving",
            "fresh",
            "respond",
            "advance",
            "repeats",
        ):
            for q in report.PROGRAMS[tag][0].cases(inputs):
                if q["lane"] == "square":
                    qmap[tag, report.digest(q)] = q
        with lzma.open(report.PUBLIC / report.TAPE) as f:
            for label, k, v in map(json.loads, f):
                q = qmap.get((label, k))
                if q:
                    cls.focus[label, k] = v | {"q": q}

    def get(self, tag, **conditions):
        return next(
            v
            for (name, _), v in self.focus.items()
            if name == tag and all(v["q"][k] == x for k, x in conditions.items())
        )

    def test_charge_after_knowledge(self):
        for time in ("briefed", "warned", "discovered"):
            v = self.get("ready", notice=time, level=9, seed=12)
            audit.verify_news(v)
            prior = v["news"][0]
            self.assertEqual(
                prior["point"], "gatehouse" if time == "briefed" else "area35"
            )
            self.assertEqual(bool(v["banish"]), time == "discovered")
        v = deepcopy(
            next(
                z
                for (tag, _), z in self.focus.items()
                if tag == "ready" and z["q"]["notice"] == "discovered" and z["invested"]
            )
        )
        v["invested"][0]["at"] = v["news"][0]["at"]
        with self.assertRaises(ValueError):
            audit.verify_news(v)

    def test_next_hit_same_spell(self):
        v = self.get(
            "shields", level=9, seed=310028, shield="hidden", arm="banish-local"
        )
        a = [w for w in v["windows"] if w["at"] == 18 and w["raw"]]
        self.assertTrue(
            a[0]["cast"] and not a[0]["stopped"] and a[1]["stopped"] and a[1]["prior"]
        )
        self.assertEqual(len(v["counters"]), 4)
        b = deepcopy(v)
        b["windows"][0]["observation"]["total"] = 19
        with self.assertRaises(ValueError):
            audit.shield(b)

    def test_cannot_spend_twice(self):
        v = deepcopy(
            self.get("shields", level=10, seed=4, shield="hidden", arm="banish-local")
        )
        hit = next(s for s in v["windows"] if s["cast"])
        hit["slots"][0] += 1
        with self.assertRaises(ValueError):
            audit.shield(v)
        open_ = self.get("shields", level=10, seed=4, shield="open", arm="banish-local")
        self.assertTrue(stats.early(open_))
        self.assertTrue(all(r["stopped"] for r in open_["windows"] if r["cast"]))

    def test_paid_recovery(self):
        v = self.get(
            "respond", shield="hidden", hears=False, watchRest=False, split=False
        )
        self.assertTrue(stats.early(v))
        self.assertEqual(
            [x["at"] for x in v["west"] if x["kind"] == "west-arrival"], [14418] * 5
        )
        actions = v["turns"]
        self.assertTrue([r for r in actions if r[:3] == [14418, "warlock", "walk"]])
        self.assertTrue(
            [r for r in actions if r[:3] == [14418, "warlock", "cast-eldritch-blast"]]
        )
        self.assertTrue(
            any(
                x["kind"] == "attended" and x["target"] == "wizard"
                for x in v["treatment"]
            )
        )
        self.assertEqual(sum(x["kind"] == "reading-complete" for x in v["research"]), 2)

    def test_real_alert(self):
        v = deepcopy(self.get("repeats", chosen="ordinary", retry=0))
        p = self.get("shields", shield="hidden", arm="banish-local", level=9, seed=12)
        west.west(v, p)
        v["west"][0]["listeners"].append("rogue")
        with self.assertRaises(ValueError):
            west.west(v, p)

    def test_slot_and_roll_dont_refresh(self):
        v = next(
            z for (tag, _), z in self.focus.items() if tag == "respond" and z["darts"]
        )
        p = self.get(
            "shields", shield=v["q"]["shield"], arm="banish-local", level=9, seed=12
        )
        b = deepcopy(v)
        b["darts"][0]["hits"][0]["id"] = b["darts"][0]["hits"][1]["id"]
        with self.assertRaises(ValueError):
            west.west(b, p)

    def test_advance_and_geometry(self):
        v = self.get("advance", retry=0, chosen="press", offset=True)
        r = self.get("repeats", retry=0, chosen="press")
        west.advance(v, r)
        west.geometry("square", None, v)
        self.assertEqual(len(v["approachMoves"]), 3)
        z = deepcopy(v)
        z["approachMoves"][0]["feet"] = 31
        with self.assertRaises(grid.RangeConflict):
            west.geometry("square", None, z)

    def test_known_ceiling(self):
        self.assertAlmostEqual(
            float(F(math.benchmark(True)["allDead"])), 0.97788517622, places=9
        )
        self.assertAlmostEqual(
            float(F(math.benchmark(False)["allDead"])), 0.81661876648, places=9
        )
        self.assertEqual(math.withstand(20), 0)

    def test_medicine_and_inventory(self):
        base = [
            x
            for x in data(report.PUBLIC / "medical.csv")
            if x["mode"] == "square"
            and x["level"] == "9"
            and x["seed"] == "741011"
            and x["arm"] == "local"
        ]
        self.assertEqual(len(base), 4)
        for x in base:
            self.assertEqual(x["full"], x["amulet"])
            self.assertEqual(x["channels"], "1" if x["amulet"] == "1" else "3")

    def test_counterspell_is_conditional(self):
        g = data(report.PUBLIC / "links.csv")
        self.assertTrue(g)
        self.assertTrue(
            all(
                z["dc"] == "17"
                and F(z["warrior"]) == F(13, 20)
                and F(z["var"]) == F(2, 5)
                for z in g
            )
        )

    def test_independent(self):
        ids = {
            (z["q"]["seed"], z["q"]["level"])
            for (tag, _), z in self.focus.items()
            if tag == "fresh"
        }
        self.assertEqual(len(ids), 32)
        self.assertFalse(any(s <= 310032 for s, n in ids))
        self.assertEqual(page.PAGE.read_bytes(), page.render())

    def test_full_rebuild(self):
        self.assertEqual(sum(report.verify().values()), 2230)
