"""Exercise source boundaries, false contact, resource and fall receipts, and paired evidence."""

import json
import unittest
from copy import deepcopy

from strength import well_view
from strength.adventure import grid_policy as grid
from strength.adventure import well_audit as audit
from strength.adventure import well_edition as build
from strength.adventure import well_geometry as arena
from strength.adventure import well_home as home
from strength.adventure import well_paired as paired
from strength.adventure import well_repeat as repeat
from strength.adventure import well_results as main
from strength.adventure import well_streams as check
from strength.adventure.cordon_grants import roll


class ShaftMechanics(unittest.TestCase):
    def test_sources(self):
        self.assertEqual(build.sources(), json.loads((build.HERE / "well_sources.json").read_bytes()))
        self.assertEqual(build.REFS["well-collision"][-1], "TCE")
        self.assertEqual(build.REFS["well-fall"][-1], "XPHB")

    def test_interrupt_before_action_receipt(self):
        def s(action, who=None, **kw):
            return [1, "scene", "ambush-source", who, dict(action=action, **kw), bool(who)]

        earlier = audit.FOES["guard-a"]
        x = {
            "steps": [
                s("inner-move", id="guard-a", path=[], feet=0, budget=80),
                s("lip-contact", id="rogue", enemy="guard-a", depth=5),
                s("lip-defense", id="rogue", guard="guard-a", depth=5),
                s("shaft-impact", id="rogue"),
                s("Scimitar", "guard-a", below=True, target="rogue", range=5),
            ]
        }
        # Use a real, legal map route for this check.
        from collections import deque

        floor = audit.lane_audit.old.prior.floors()["h8"]
        todo = deque([[earlier]])
        seen = {earlier}
        while todo:
            path = todo.popleft()
            a, b = path[-1]
            if path[-1] == audit.TOP:
                break
            for t in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                if t in floor and t not in seen:
                    seen.add(t)
                    todo.append([*path, t])
        self.assertEqual(path[-1], audit.TOP)
        x["steps"][0][4].update(path=path, feet=5 * (len(path) - 1), budget=80)
        for mode in grid.MODES:
            audit.surface(mode, None, x)
        for bad in (2, 4):
            v = deepcopy(x)
            v["steps"][bad][4].update(depth=10, range=10)
            with self.assertRaises(grid.RangeConflict):
                audit.surface("square", None, v)

    def test_falling_at_zero_and_odd_share(self):
        seed = next(
            n for n in range(1, 100) if sum(roll(n, 6, "shaft-impact", "rogue", 5, j) for j in range(2)) % 2
        )
        dice = [roll(seed, 6, "shaft-impact", "rogue", 5, j) for j in range(2)]
        total = sum(dice)
        start = {"id": "rogue", "why": "unconscious", "depth": 5, "slow": False}
        empty = {"hp": 0, "dead": False, "failures": 0, "stable": False}

        def loss(k):
            return {"id": k, "amount": total // 2, "before": empty.copy(), "after": dict(empty, failures=1)}

        contact = {
            "id": "rogue",
            "other": "wizard",
            "automatic": True,
            "hit": True,
            "kind": "landing",
            "die": None,
            "depth": 30,
        }
        x = {
            "id": "rogue",
            "depth": 5,
            "height": 25,
            "slow": False,
            "raw": total,
            "amount": total,
            "faces": dice,
            "contact": contact,
            "ownLoss": loss("rogue"),
            "victim": loss("wizard"),
        }
        self.assertEqual(audit.impact(seed, start, x), 1)
        for changed in [
            dict(x, amount=0),
            dict(x, height=30),
            dict(x, faces=dice[:1]),
            dict(x, victim=None),
            dict(x, ownLoss=dict(x["ownLoss"], amount=total)),
            dict(x, victim=dict(x["victim"], after=empty)),
        ]:
            with self.assertRaises(ValueError):
                audit.impact(seed, start, changed)

    def test_same_draw_address_in_another_sequence(self):
        start = [["shared", 1, 1, 2, 2, 2, "road", 0, "goblin", "initiative", "", 0, 20, 1]]
        for k in audit.IDS:
            start.append([k, 1, 1, 2, 2, 2, "road", 0, k, "initiative", "", 0, 20, 1])
        y = {"q": {"seed": 42}, "addressed": start}
        a, b = check.check_draws(y, "fixedInit")
        self.assertEqual((len(a), len(b)), (5, 5))
        bad = deepcopy(y)
        bad["addressed"][0][5] = 1
        with self.assertRaises(ValueError):
            check.check_draws(bad, "fixedInit")
        for index in (1, 13):
            bad = deepcopy(y)
            bad["addressed"][0][index] += 1
            with self.assertRaises(ValueError):
                check.check_draws(bad, "observe")

    def test_activation_is_not_conditioned_on_survival(self):
        q = {"level": 1, "seed": 123, "grid": "square"}
        visible = [0, "world", "room", None, {"action": "lip-contact"}, False]
        x = {"q": q, "steps": [visible], "delivered": False}
        self.assertTrue(repeat.witnessed(x))
        self.assertTrue(repeat.witnessed(dict(x, delivered=True)))
        self.assertFalse(repeat.witnessed(dict(x, steps=[])))
        self.assertEqual(len(repeat.batches()), 512)
        self.assertEqual(len(set(repeat.batches())), 512)


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = home.public()
        cls.model = well_view.model()

    def test_saved_page(self):
        self.assertEqual(well_view.PAGE.read_bytes(), well_view.render())
        self.assertEqual(len(self.model["teams"]), 768)
        self.assertEqual(len(self.model["space"]), 16)
        self.assertEqual(self.model["primary"], self.book["primary"])

    def test_unchanged_question_never_changes_its_die(self):
        for file in ("stream", "repeat-stream"):
            for v in well_view.records(file):
                self.assertEqual(int(v["net"]), int(v["full"]) - int(v["ref"]))
                self.assertGreater(int(v["sameQuestion"]), 0)
                if v["mode"] == "observe":
                    self.assertGreater(int(v["differentValue"]), 0)
                else:
                    self.assertEqual(int(v["differentValue"]), 0)

    def test_reconstruct_aggregate_after_reunion(self):
        rows = main.lane_results.initial.old.read(main.PUBLIC / "routes.csv.gz")
        self.assertEqual(len(rows), 22528)
        for row in rows:
            for f in ("level", "seed", *audit.FIELDS):
                row[f] = int(row[f])
        totals, margin, effects = paired.plans(rows)
        for name, expected in (("current", totals), ("paired-current", margin), ("effects-current", effects)):
            self.assertEqual([{k: str(v) for k, v in r.items()} for r in expected], well_view.records(name))
        for key, series in self.model["teams"].items():
            _mode, reg, part, _rule, _lv, _arm, _side = key.split("/")
            self.assertEqual(sum(series[-3:]), series[0] * 4)
            self.assertEqual(series[0], (48 if reg == "initial" else 128) * (2 if part == "all" else 1))
        for rec in well_view.records("wait"):
            self.assertEqual(int(rec["due"]) - int(rec["start"]), 600)
            self.assertEqual(int(rec["spent"]) + int(rec["cleared"]), int(rec["due"]))
            self.assertLess(int(rec["due"]), int(rec["light"]))
        for rec in well_view.records("care"):
            self.assertLessEqual(int(rec["borrowed"]), int(rec["potions"]))
            self.assertGreaterEqual(int(rec["elapsed"]), 12 * int(rec["potions"]))

    def test_overlapping_predecessor_is_not_an_active_score(self):
        report = arena.public()
        self.assertEqual(report["prior"], "quarantined")
        for r in well_view.records("space"):
            self.assertGreater(int(r["startH6"]), 0)
            self.assertGreater(int(r["inH6"]), 0)
            self.assertGreater(int(r["moves"]), 0)
            self.assertGreaterEqual(int(r["won"]), int(r["melee"]))
            self.assertEqual(int(r["melee"]), int(r["rogue"]) + int(r["replacement"]) - int(r["both"]))
        for r in self.model["teams"]:
            self.assertIn(r.split("/")[0], ("current", "before"))

    def test_party_does_not_pay_a_fallen_carriers_debt_by_magic(self):
        records = main.lane_results.initial.old.read(main.PUBLIC / "home.csv.gz")
        for r in records:
            if r["after"] == "delivered":
                self.assertLess(int(r["dead"]), 4)
        self.assertTrue(any(r["after"] == "delivered" and int(r["dead"]) for r in records))

    def test_both_rulers_reject_occupied_points(self):
        for rule in grid.MODES:
            with self.assertRaises(grid.RangeConflict):
                arena.trace(
                    rule,
                    7,
                    {"units": [{"xy": [0, 5, 0]}], "room": "road", "point": [0, 5, 0], "kind": "start"},
                )
        self.assertEqual(arena.distance("square", (0, 0, 0), (10, 0, 10)), 10)
        self.assertEqual(arena.distance("alternating", (0, 0, 0), (10, 0, 10)), 15)

    def test_ordinary_policy_and_stress_are_distinct(self):
        sample = self.model["teams"]

        def table(arm, role="full"):
            return sample["current/repeat/all/square/2/" + arm + "/" + role]

        self.assertEqual(table("hands")[4:7], [0, 0, 0])
        self.assertEqual(table("open")[5], 0)
        self.assertGreater(table("exit")[5], 0)
        self.assertEqual(table("exit")[8], 0)
        self.assertGreater(table("bump")[8], 0)
        self.assertEqual(table("noAid")[12], 0)
        for side in ("full", "ref"):
            self.assertEqual(table("sides", side)[9], 0)

    def test_reserved_slot_is_not_free(self):
        for k, vals in self.model["slots"].items():
            n, answered, entered, available, _fall, delivered = vals
            self.assertGreaterEqual(n, answered)
            self.assertGreaterEqual(answered, entered)
            self.assertGreaterEqual(entered, available)
            self.assertGreaterEqual(entered, delivered)
            if k.endswith("/spend"):
                self.assertEqual(self.model["teams"]["current/" + k[:-6] + "/exit/full"][1], delivered)
        self.assertEqual(len(self.model["slots"]), 48)

    def test_symmetric_geometry(self):
        book = paired.public()
        self.assertEqual(len(book["geometry"]), 16)
        for result in book["geometry"].values():
            self.assertNotIn("alternating", result["quarantined"])
        self.assertFalse(book["rankEligible"])
