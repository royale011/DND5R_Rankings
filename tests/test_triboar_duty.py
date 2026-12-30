"""Stable checkpoints, aid actually provided and fixed paired denominators."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import triboar_choices
from strength.adventure import drake_proof as cave
from strength.adventure import grid_policy
from strength.adventure import raiders_recovery as ending
from strength.adventure import raiders_report as study
from strength.adventure import raiders_tables as tables
from strength.adventure.chapter_trials import save
from strength.adventure.replay_csv import csv_bytes


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = study.verify()
        cls.rows = study.rows("battles")
        cls.people = study.rows("residents")
        cls.by = {
            (t["grid"], t["side"], t["trial"], int(t["seed"])): t for t in cls.rows
        }

    def test_same_openings_and_disjoint_safety(self):
        self.assertEqual(len(self.by), 192 * len(study.NAMES))
        for t in self.rows:
            n = lambda k, t=t: int(t[k])
            self.assertEqual(
                n("residentAlive") + n("residentDeaths") + n("residentOpen"), 8
            )
            self.assertEqual(
                n("guardStanding") + n("guardStable") + n("guardOpen") + n("guardDead"),
                4,
            )
            self.assertEqual(n("selfSafe") + n("othersSafe"), n("safe"))
            self.assertLessEqual(n("postDeath"), n("arrived"))
            self.assertEqual(n("postDeath") + n("beforeDeath"), n("residentDeaths"))
            self.assertLessEqual(n("stopped"), n("inPassing"))
            self.assertLessEqual(n("reachedAfterHelp"), n("helped"))
            self.assertEqual(n("safe") + n("dead") + n("unknown"), 4)

    def test_command_changes_the_route_not_the_right_to_attack(self):
        for t in self.rows:
            if t["trial"] in ("previous", "chase", "chase_units", "advance_chase"):
                continue
            self.assertEqual(
                int(t["civilTarget"]) + int(t["horseTarget"]) + int(t["pursuit"]), 0
            )
            if t["trial"] in ("guard", "guard_units"):
                self.assertEqual(t["attacks"], t["oa"])
            for d in json.loads(t["example"]):
                self.assertTrue(d["id"].startswith("orog-"))
                self.assertFalse(str(d["aim"]).startswith("civil-"))
                self.assertIn(len(d["blows"]), (1, 2))
                if d["pathIndex"]:
                    self.assertEqual(d["path"][d["pathIndex"] - 1], d["from"])
                for target, feet, *_ in d["blows"]:
                    self.assertEqual(target, d["target"])
                    self.assertEqual(feet, 5)
        self.assertTrue(
            any(int(t["pursuit"]) for t in self.rows if t["trial"] == "chase_units")
        )

    def test_same_person_and_same_attack_before_the_decision(self):
        subset = {
            (r["side"], r["trial"]): r
            for r in self.people
            if r["grid"] == "square"
            and r["name"] == "civil-1"
            and r["seed"] == "35122201"
        }
        a, b, c = [
            subset[k]
            for k in [("party", "route_units"), ("party", "orders"), ("ref", "orders")]
        ]
        self.assertEqual([json.loads(k["harm"])[0][6] for k in (a, b, c)], [7, 7, 7])
        self.assertEqual([len(json.loads(k["harm"])) for k in (a, b, c)], [2, 1, 1])
        self.assertEqual([a["status"], b["status"], c["status"]], ["D", "A", "D"])
        (heal,) = json.loads(b["treatment"])
        self.assertEqual(
            (heal["action"], heal["at"], heal["distance"], b["arrival"]),
            ("Healing Word", 18, 45, "38"),
        )
        self.assertEqual(json.loads(c["treatment"]), [])
        self.assertEqual(
            self.by["square", "party", "orders", 35122201]["partyStatus"], "DDDD"
        )
        self.assertEqual(self.by["square", "party", "orders", 35122201]["kept"], "0")

    def test_groups_and_controlled_mounts(self):
        for k, n in [("orders", 8), ("merged", 6), ("individual", 34)]:
            left, right = [
                self.by["square", side, k, 35122201] for side in ("party", "ref")
            ]
            self.assertEqual(left["turnOrder"], right["turnOrder"])
            self.assertEqual(len(json.loads(left["turnOrder"])), n)
        ctrls = {
            r["trial"]: r
            for r in self.rows
            if r["side"] == "party"
            and r["grid"] == "square"
            and r["seed"] == "35122201"
        }
        direct, sweep = [json.loads(ctrls[k]["legs"])[0] for k in ("line", "sweep")]
        for k in ["start", "destination", "original", "paid", "carry"]:
            self.assertEqual(direct[k], sweep[k])
        self.assertFalse(direct["contact"])
        self.assertTrue(sweep["contact"])
        self.assertEqual(direct["paid"], 30)

    def test_ruler_fallback(self):
        sample = {k: {"primary": "square", "quarantined": {}} for k in study.LAYOUT}
        self.assertEqual(study.decide("square", sample), "square")
        sample["s1"] = {"primary": "alternating", "quarantined": {"square": ["range"]}}
        self.assertEqual(study.decide("square", sample), "alternating")
        sample["s2"]["quarantined"]["alternating"] = ["range"]
        with self.assertRaises(grid_policy.RangeConflict):
            study.decide("square", sample)
        with self.assertRaises(ValueError):
            study.decide("square", {})

    def test_no_death_or_resource_adjustment_to_task(self):
        x = {
            "kept": 1,
            "arrived": 6,
            "message": 1,
            "relicOpen": 0,
            "arrivalOpen": 1,
            "messageOpen": 0,
        }
        self.assertEqual(tables.score(x), (710, 755))
        self.assertEqual(
            tables.score(x),
            tables.score(x | {"dead": 4, "afterDeath": 6, "upcasts": 2}),
        )
        self.assertTrue(
            all(
                h[k] is False
                for h in (self.h, ending.verify(), cave.verify())
                for k in ("rankEligible", "scoresWritten")
            )
        )

    def test_rebuild(self):
        with TemporaryDirectory() as name:
            out = Path(name)
            for k, records in tables.build(self.rows, study.NAMES).items():
                f = save(out, k, records)[0]
                self.assertEqual(
                    csv_bytes(out / f), csv_bytes(study.PUBLIC / study.file(k))
                )
            for k, records in cave.summarize(
                (cave.turn_report.rows("1B-records"), cave.rows("moments"))
            ).items():
                f = save(out, k, records)[0]
                self.assertEqual(
                    csv_bytes(out / f), csv_bytes(cave.PUBLIC / cave.file(k))
                )
            saved = save(
                out,
                "safe",
                ending.summarize(ending.data(ending.PUBLIC / "openings.csv")),
            )[0]
            self.assertEqual(csv_bytes(out / saved), csv_bytes(ending.PUBLIC / saved))

    def test_unclaimed_gift_depends_on_who_is_left(self):
        r = {"life": "DDDD", "gap": 0, "gift": 0, "unresolvedGift": 1, "cleared": 1}
        self.assertEqual(cave.gift_at_end(r)["unresolvedGift"], 0)
        self.assertEqual(cave.gift_at_end(r)["cleared"], 1)
        self.assertEqual(cave.gift_at_end(r | {"life": "SDDD"})["unresolvedGift"], 1)
        self.assertEqual(cave.gift_at_end(r | {"gap": 1})["unresolvedGift"], 1)

    def test_fume_drakes_at_the_right_time(self):
        for t in cave.rows("moments"):
            order = json.loads(t["initiative"])
            self.assertEqual({p[2] for p in order[:3]}, {"drake-1"})
            self.assertEqual(len({p[3] for p in order[:3]}), 1)
            self.assertEqual(len(order), 6 if int(t["cleared"]) else 3)
            if len(order) > 3:
                self.assertEqual(
                    [v[2] for v in order[3:]], ["fire-snake", "drake-4", "drake-4"]
                )
                self.assertEqual(order[-1][3:], order[-2][3:])
        self.assertTrue(
            all(int(t["n"]) == 128 for t in cave.rows("grouped") if t["part"] == "all")
        )

    def test_recovery_needs_a_real_route(self):
        self.assertEqual(ending.walk((0, -240), set(), {(0, -240)}), [])
        self.assertEqual(
            ending.walk(
                (0, -240), {(5, -240), (-5, -240), (0, -235), (0, -245)}, set()
            ),
            [],
        )
        self.assertEqual(ending.walk((0, -240), set(), set()), [(0, -240), (0, -245)])
        self.assertEqual(len(ending.squares([-62.5, 2.5], 10)), 4)
        for v in ending.data(ending.PUBLIC / "patients.csv"):
            self.assertEqual(int(v["due"]), int(v["at"]) + 3600 * int(v["hours"]))
            if int(v["couldExit"]):
                self.assertEqual(v["burning"], "0")
                self.assertGreaterEqual(int(v["begin"]), int(v["due"]))
                self.assertEqual(json.loads(v["path"])[-1][1], -245)
            r = self.by[v["grid"], v["side"], v["trial"], int(v["seed"])]
            self.assertGreater(
                int(r["residentOpen" if v["who"].startswith("civil-") else "unknown"]),
                0,
            )
            self.assertEqual(r["standing"], "")

    def test_advance_after_aid_only_within_remaining_speed(self):
        visible = self.by["square", "party", "advance", 35122207]
        before = self.by["square", "party", "orders", 35122207]
        self.assertEqual(int(visible["arrived"]) - int(before["arrived"]), 1)
        self.assertEqual((visible["kept"], before["kept"]), ("0", "1"))
        self.assertEqual(json.loads(visible["moveAfterAid"])[0]["after"], [25, -90])
        for t in self.rows:
            if not t["trial"].startswith("advance"):
                continue
            receipt = json.loads(t["moveAfterAid"])
            self.assertEqual(len(receipt), int(t["castAid"]))
            if t["side"] == "ref":
                arm = {
                    "advance": "orders",
                    "advance_chase": "chase_units",
                    "advance_line": "line",
                }[t["trial"]]
                old = self.by[t["grid"], "ref", arm, int(t["seed"])]
                self.assertEqual(t["trace"], old["trace"])
            elif receipt:
                self.assertLessEqual(
                    sum(z["cost"] for z in receipt[0]["payment"]), receipt[0]["budget"]
                )

    def test_page(self):
        self.assertEqual(triboar_choices.render(), triboar_choices.PAGE.read_bytes())
        self.assertIn("同样走 30 尺", triboar_choices.PAGE.read_text())
