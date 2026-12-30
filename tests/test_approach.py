"""Checks from public evidence only. No reliance on a user's cache."""

import tempfile
import unittest
from collections import Counter
from itertools import product
from pathlib import Path

from strength import approach_view as view
from strength.adventure import approach_metrics as agg
from strength.adventure import approach_postcheck as shots
from strength.adventure import approach_report as report
from strength.adventure import approach_travel as movement
from strength.adventure import grid_policy
from strength.adventure.chapter_trials import save


def read(name):
    return report.read(report.PUBLIC / name)


class FirstResponse(unittest.TestCase):
    def test_reject_mixed_map_units(self):
        roster = [{"id": m, "point": c} for m, c in zip("abc", ([10, 12], [9, 12], [9, 13]), strict=True)]
        guards = [
            {"id": m, "point": c} for m, c in zip(shots.GUARDS, ([12, 14], [13, 15], [16, 16]), strict=True)
        ]
        first = {"id": "watch-chief", "target": "a", "method": "Javelin"}

        def course(mode, amount):
            edge = -int(amount > 30)
            return {
                "q": {"grid": mode, "posture": "wade"},
                "contact": {
                    "party": roster,
                    "guards": guards,
                    "shots": [dict(first, range=amount, edge=edge)],
                },
            }

        def check(square, alt):
            return grid_policy.choose(
                {"square": {1: course("square", square)}, "alternating": {1: course("alternating", alt)}},
                shots.geometry,
            )

        self.assertEqual(check(30, 40)["primary"], "square")
        self.assertEqual(check(6, 40)["primary"], "alternating")
        with self.assertRaises(grid_policy.RangeConflict):
            check(6, 6)
        with self.assertRaises(grid_policy.RangeConflict):
            check(30, 6)

    def test_no_dead_passenger(self):
        base = {
            "checkpoint": {"entered": 10202},
            "guide": {"rescuedAt": None},
            "remaining": [["a", 0, True]],
            "haul": {"legs": []},
        }
        self.assertFalse(movement.needs(base))
        base["haul"]["legs"].append({"at": 10200, "to": "junction"})
        self.assertFalse(movement.needs(base))
        base["haul"]["legs"].append({"at": 14400, "to": "threshold"})
        self.assertTrue(movement.needs(base))
        base["remaining"] = [["a", 5, False]]
        self.assertFalse(movement.needs(base))


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.public()
        cls.rows = [agg.raw(r) for r in read("routes.csv.gz")]

    def test_all_routes_recompute(self):
        with tempfile.TemporaryDirectory() as t:
            for name, items in agg.collapse(agg.book(self.rows), self.meta["primary"]).items():
                save(Path(t), name, items)
                self.assertEqual(
                    (Path(t) / (name + ".csv")).read_bytes(),
                    (report.PUBLIC / (name + ".csv")).read_bytes(),
                    name,
                )

    def test_no_mix_and_no_late_choice(self):
        for bad in [
            self.rows[:-1],
            self.rows + [self.rows[0]],
            [dict(self.rows[0], fork="other")] + self.rows[1:],
        ]:
            with self.assertRaises(ValueError):
                agg.book(bad)
        self.assertIs(self.meta["rankEligible"], False)
        self.assertIs(self.meta["scoresWritten"], False)
        self.assertTrue(
            all(not r["quarantined"] for r in (*self.meta["geometry"].values(), *self.meta["watch"].values()))
        )
        self.assertEqual(self.meta["primary"], "square")

    def test_clock_and_actual_alarm(self):
        self.assertEqual(Counter(x["model"] for x in self.rows), dict.fromkeys(agg.ARMS, 2921))
        for x in self.rows:
            self.assertLess(x["look"], x["signed"])
            self.assertLessEqual(x["signed"], 21600)
            self.assertEqual(x["safe"] + x["unknown"] + x["dead"], 4)
            self.assertEqual(x["total"], 3 + x["escort"])
            if x["model"] == "urgent":
                self.assertIsNone(x["meet"])
                self.assertLess(x["entered"], x["signed"])
            else:
                self.assertEqual(x["meet"], 86400)
                self.assertEqual(x["entered"], 92415)
            if x["alarm"] is not None:
                self.assertLess(x["alarm"], x["entered"])
                self.assertEqual(x["status"], "report")
            else:
                self.assertEqual(x["status"], "on-guard" if x["model"] == "alert" else "routine")
            if x["escort"]:
                self.assertLessEqual(x["release"], x["safeAt"])
                self.assertGreaterEqual(x["safeAt"], x["entered"])

    def test_future_clock_does_not_change_old_decisions(self):
        s = read("matching.csv.gz")
        self.assertEqual(len(s), 2921)
        self.assertEqual(sum(x["sameOutcome"] == "0" for x in s), 3)
        self.assertTrue(all(x["hitLater"] == "1" for x in s if x["sameOutcome"] == "0"))
        self.assertTrue(all(x["sameSurvivors"] == "1" for x in s if x["sameReady"] == "1"))
        for x in read("movement.csv.gz"):
            self.assertEqual(x["sameGoals"], "1")
            self.assertEqual(x["sameCrew"], "1")
            if x["before"]:
                self.assertGreaterEqual(int(x["before"]), int(x["after"]))

    def test_separate_timed_objectives(self):
        for x in read("windows.csv"):
            observed = [int(x[k]) for k in ("look", "entered", "release", "safeAt")]
            self.assertEqual(observed, sorted(observed, reverse=True))
            self.assertEqual(int(x["signed"]), int(x["split"]))
            if x["hours"] in ("8", "24") and x["model"] != "urgent":
                self.assertEqual(int(x["entered"]), 0)
            if x["hours"] == "8":
                self.assertEqual(int(x["safeAt"]), 0)
        for x in read("warnings.csv"):
            self.assertEqual(int(x["assemble_escort"]), int(x["onlyWait"]) + int(x["both"]))
            self.assertEqual(int(x["urgent_escort"]), int(x["onlyQuick"]) + int(x["both"]))
            if x["watch"] == "report":
                self.assertTrue(
                    all(x["assemble_" + k] == x["alert_" + k] for k in ("escort", "safe", "open", "dead"))
                )

    def test_same_force_contact_cohort(self):
        m = read("post.csv.gz")
        c = Counter((r["grid"], r["seed"], r["side"], r["level"], r["driver"]) for r in m)
        self.assertEqual(set(c.values()), {6})
        self.assertEqual(len(c), 378)
        self.assertTrue(
            all(int(r["firstDown"]) <= int(r["down"]) <= int(r["injured"]) <= int(r["early"]) for r in m)
        )
        self.assertTrue(all(r["first"] != r["driver"] for r in m))
        self.assertTrue(any(int(x["shield"]) for x in m))
        self.assertFalse(any(int(x["shield"]) for x in m if x["side"] == "ref" or x["driver"] == "wizard"))
        for g in read("contact.csv"):
            d = [
                r
                for r in m
                if r["mode"] == g["mode"]
                and r["grid"] == g["grid"]
                and (g["side"] == "all" or (r["side"], r["level"]) == (g["side"], g["level"]))
            ]
            self.assertEqual(len(d), int(g["n"]))
            for k in ("early", "injured", "down", "shots", "shield", "spentHP"):
                self.assertEqual(sum(int(x[k]) for x in d), int(g[k]))

    def test_early_healing_requires_reaction_and_actual_payment(self):
        from strength.adventure import approach_first as first
        from strength.adventure import approach_formation as controls
        from strength.adventure import approach_trigger as ready

        first.public()
        ready.public()
        controls.public()
        rows = read("ready-detail.csv.gz")
        self.assertEqual(len(rows), 756)
        for r in rows:
            self.assertEqual(int(r["prepared"]), int(r["outcome"] != "not-cast"))
            self.assertEqual(int(r["released"]), int(r["outcome"] == "released"))
            if int(r["prepared"]):
                self.assertGreaterEqual(int(r["afterSlots"]), 1)
                self.assertNotEqual(r["driver"], "cleric")
        self.assertEqual(len(read("response.csv.gz")), 2268)
        for r in read("cycle-check.csv"):
            self.assertEqual(
                int(r["prepared"]), sum(int(r[k]) for k in ("held", "lost", "released", "incapacitated"))
            )
            self.assertEqual(int(r["gain"]) - int(r["loss"]), int(r["readyUp"]) - int(r["aidUp"]))

    def test_turn_order_does_not_move_with_the_assignment(self):
        from strength.adventure import approach_formation as controls

        seen = {}
        data = []
        for row in read("formation.csv.gz"):
            idx = tuple(row[k] for k in ("grid", "mode", "level", "side", "seed"))
            r = seen.setdefault(idx, [])
            r.append(row["lead"])
            self.assertNotEqual(row["lead"], row["driver"])
            data.append(
                {k: int(v) if v.isdigit() and k not in ("original", "current") else v for k, v in row.items()}
            )
        self.assertEqual(len(seen), 756)
        self.assertTrue(all(len(v) == len(set(v)) == 3 for v in seen.values()))
        for expected, r in zip(read("cycle-check.csv"), controls.aggregate(data), strict=True):
            self.assertEqual({k: str(v) for k, v in r.items()}, expected)
        proof = [v for v in read("cycle-check.csv") if v["mode"] == "scout" and v["grid"] == "square"]
        self.assertEqual([int(v["readyUp"]) for v in proof], [181, 172, 163])

    def test_48_hours_means_arrival_not_departure(self):
        changed = read("movement.csv.gz")
        self.assertEqual(len(changed), 1725)
        self.assertEqual(sum(int(x["legs"]) for x in changed), 4920)
        self.assertEqual(
            sum(
                bool(x["before"]) and int(x["before"]) > 172800 >= int(x["after"])
                for x in changed
                if x["run"] == "assemble-repeat-full" and x["grid"] == "square" and x["level"] == "2"
            ),
            40,
        )
        rows = [
            r
            for r in read("windows.csv")
            if r["source"] == "repeat"
            and r["level"] == "2"
            and r["side"] == "full"
            and r["grid"] == "square"
            and r["model"] == "assemble"
        ]
        self.assertEqual(
            [(int(r["release"]), int(r["safeAt"])) for r in rows if r["hours"] in ("30", "48")],
            [(154, 0), (154, 154)],
        )

    def test_real_page(self):
        self.assertEqual(view.PAGE.read_bytes(), view.render())
        self.assertIn('href="approach.html"', (view.PAGE.parent / "convoy.html").read_text())
        for source, level, grid in product(("archive", "repeat"), ("1", "2"), grid_policy.MODES):
            g = view.model()["cells"][f"{source}/{level}/{grid}"]
            self.assertEqual(g["gaps"]["assemble"]["n"], 256)
