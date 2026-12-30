"""One intervention, one cost, multiple independently observed outcomes."""

import csv
import gzip
import json
from collections import Counter
from types import SimpleNamespace as NS
from unittest import TestCase

from strength import relief_view as ui
from strength.adventure import grid_policy as grid
from strength.adventure import relief_report as report
from strength.adventure import relief_results as census
from strength.adventure import relief_road as road
from strength.adventure import relief_road_report as trail
from strength.adventure import relief_scope as scope
from strength.adventure import relief_shop_report as shop
from strength.adventure import relief_station as station
from strength.adventure.fort_map import cells
from strength.adventure.live_pilot import sha
from strength.adventure.secure_people import Status
from strength.adventure.watch_trail import TRACK


def participant(pt, size=1):
    return NS(
        pos=pt,
        size=size,
        tiles=cells(pt, size),
        life=NS(dead=False),
        vanish=None,
        can_move=True,
        move=5,
        parity=0,
        active=True,
        awake=True,
        card=True,
    )


class Decisions(TestCase):
    def test_known_order_is_not_guessed(self):
        self.assertTrue(station.choose("known", True, True, "before"))
        self.assertTrue(station.choose("known", True, True, "clear"))
        for risk in ("late", "unknown"):
            self.assertFalse(station.choose("known", True, True, risk))
        self.assertFalse(station.choose("known", True, False, "before"))
        self.assertFalse(station.choose("known", False, True, "before"))
        self.assertFalse(station.choose("stay", True, True, "before"))
        with self.assertRaises(ValueError):
            station.choose("lookahead", True, True, "before")

    def test_action_spent(self):
        p = participant((-1, 62))
        p.main = False
        self.assertIsNone(station.backstep(None, p, None, []))
        p.main = True
        p.move = 0
        self.assertIsNone(station.backstep(None, p, None, []))

    def test_geometry_and_fallback(self):
        step = {"path": [[0, 0], [1, 1]], "at": [0, 1], "move": 10, "cost": 5, "phase": 1, "end": 1}
        alt = {**step, "cost": 10, "end": 0}
        a = {"square": {1: step}, "alternating": {1: alt}}
        self.assertEqual(grid.choose(a, census.audit_step)["primary"], "square")
        step["cost"] = 10
        self.assertEqual(grid.choose(a, census.audit_step)["primary"], "alternating")
        alt["end"] = 1
        with self.assertRaises(grid.RangeConflict):
            grid.choose(a, census.audit_step)

    def test_large_passenger_any_visible_occupied_cell(self):
        for m in grid.MODES:
            g = object.__new__(road.FirstLeg)
            p = participant((0, 64))
            centaur = participant((-4, 64), 2)
            g.floor = TRACK
            g.mode = m
            g.force = None
            g.party = [p, centaur]
            g.enemy = {}
            self.assertFalse(g.sight(p, centaur, 10))
            path, price, _k = g.location(p, g.party)
            self.assertEqual(price, 5)
            self.assertTrue(g.sight_at(path[-1], 1, centaur.pos, 2, 10))
            self.assertFalse(g.sight_at(path[-1], 1, centaur.pos, 1, 10))
            p.move = 0
            self.assertIsNone(g.location(p, g.party))

    def test_eligibility_does_not_mean_go(self):
        self.assertFalse(road.trigger("stay", 2, 2, True, "none"))
        self.assertFalse(road.trigger("standard", 1, 3, True, "before"))
        self.assertTrue(road.trigger("standard", 1, 3, True, "unknown"))
        self.assertTrue(road.trigger("standard", 2, 2, False, "none"))
        self.assertFalse(road.trigger("last", 2, 2, True, "late"))
        self.assertTrue(road.trigger("last", 3, 1, False, "none"))
        self.assertFalse(road.trigger("first", 0, 4, True, "unknown"))

    def test_must_be_in_range_and_seen(self):
        proof = [
            2,
            0,
            [42, 0, 0, 4],
            [1] * 9,
            20,
            0,
            [[[0, 64]], 0, 0],
            "none",
            [0, 64],
            [[0, 64], [1, 64], [0, 63], [1, 63]],
            list(range(4)),
        ]
        trail.check("square", 0, proof)
        proof[-2][2] = [0, 72]
        with self.assertRaises(grid.RangeConflict):
            trail.check("square", 0, proof)

    def test_not_two_trips_or_two_jobs(self):
        mask = dict.fromkeys(road.FIELDS, 0)
        mask.update(safe=15, slot=1, spentScroll=1, home=1, dispatch=1)
        with self.assertRaises(ValueError):
            trail.validate(list(mask.values()), None, None, "stay")
        mask.update(slot=0, joined=1)
        with self.assertRaises(ValueError):
            trail.validate(list(mask.values()), None, None, "stay")

    def test_door_waits_are_actions(self):
        self.assertEqual(shop.entry({"arrangement": "rear"}), {"cleric": 2, "warlock": 2, "wizard": 3})
        self.assertEqual(shop.entry({"arrangement": "partner"}), {"cleric": 1, "warlock": 2, "wizard": 2})
        self.assertEqual(shop.entry({"arrangement": "duo"}), {"cleric": 1, "warlock": 1, "wizard": 2})


class Outputs(TestCase):
    def test_signed_data(self):
        pins = report.verify()
        self.assertEqual(len(list(scope.catalogue(pins["anchors"]))), 22)
        audit = json.loads((ui.DIR / "audit.json").read_bytes())
        self.assertFalse(audit["rankEligible"])
        self.assertEqual(audit["source"], sha(report.PINS.read_bytes()))
        for f, h in audit["code"].items():
            self.assertEqual(h, sha((report.HERE / f).read_bytes()))
        for f, n, h in audit["files"]:
            p = ui.DIR / f
            self.assertEqual(sha(p.read_bytes()), h)
            content = gzip.decompress(p.read_bytes()) if f.endswith(".gz") else p.read_bytes()
            self.assertEqual(len(content.splitlines()), n + 1, f)
        self.assertEqual(audit["station"]["unshared"], 6)
        self.assertEqual(audit["cave"]["exposed"], audit["keyed"]["offers"])
        self.assertEqual(audit["keyed"]["arms"], 3 * audit["keyed"]["offers"])

    def test_all_parties_and_intervals(self):
        model = ui.model()
        self.assertEqual(len(model["rows"]), 512)
        self.assertEqual(ui.PAGE.read_bytes(), ui.render())
        for key, v in model["rows"].items():
            r = dict(zip(model["fields"], v, strict=True))
            self.assertLessEqual(r["carrierSelf"], r["roadTrip"])
            who, _, p, m = key.split("|")
            a = dict(zip(model["fields"], model["rows"][f"{who}|stay|{p}|{m}"], strict=True))
            self.assertEqual(r["improved"] - r["worse"], r["safe"] - a["safe"])
        with (ui.DIR / "shop.csv").open(encoding="utf-8-sig") as fp:
            rows = list(csv.DictReader(fp))
        self.assertEqual(len(rows), 40)
        self.assertTrue(all(float(z["netFloor"]) <= float(z["netCeiling"]) for z in rows))

    def test_reversal_labels(self):
        with gzip.open(ui.DIR / "opposite.csv.gz", "rt", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        audit = json.loads((ui.DIR / "audit.json").read_bytes())
        self.assertEqual(len(rows), audit["opposite"])
        self.assertEqual(sum(int(r["both"]) for r in rows), audit["both"])
        for r in rows:
            left = int(r["first"]) + int(r["second"])
            self.assertLess(left * int(r["net"]), 0)
            self.assertEqual(left - int(r["refFirst"]) - int(r["refSecond"]), int(r["net"]))

    def test_person_fates_not_combined(self):
        counts = Counter()
        with (ui.DIR / "previous.csv").open(encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                self.assertEqual(int(r["safe"]) + int(r["dead"]) + int(r["pending"]), 4 * int(r["n"]))
                counts[r["card"]] += 1
        self.assertEqual(set(counts), {"1E", "2A", "2D", "4A", "4D"})
        with self.assertRaises(ValueError):
            Status(3, 1, 0)
