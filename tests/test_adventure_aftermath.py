"""Recorded campaigns, same original actors and deadlines, no credit for an observation cap."""

import csv
import json
import unittest
from copy import deepcopy

from strength.adventure import aftermath_audit as audit
from strength.adventure import aftermath_evidence as evidence
from strength.adventure import aftermath_report as report
from strength.adventure import aftermath_scores as score
from strength.adventure import grid_policy


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = {
            day: evidence.decode_rows(report.PUBLIC, day) for day in evidence.DAYS
        }

    def record(self, day, match):
        row = next(x for x in self.runs[day] if match(x["input"], x["observation"]))
        return deepcopy(row["input"]), deepcopy(row["observation"])

    def test_no_public_score_or_mixed_rules(self):
        facts = report.verify()
        self.assertFalse(facts["rankEligible"])
        self.assertEqual(
            {k: v["runs"] for k, v in facts["days"].items()},
            {"2A": 512, "4D": 1408, "4A": 896},
        )
        for k, v in facts["days"].items():
            self.assertEqual(
                v["ruling"],
                {"primary": "straight" if k == "4D" else "square", "quarantined": {}},
            )
        with (report.PUBLIC / "prior-observations.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len({r["identity"] for r in rows}), 574)
        self.assertEqual(len(rows), 4512)
        self.assertEqual(sum(int(r["pairs"]) for r in rows), 7206400)
        self.assertTrue(
            all(float(r["netTeamLow"]) <= float(r["netTeamHigh"]) for r in rows)
        )

    def test_full_batch_fallback_then_refusal(self):
        day = "2A"
        index, hist = json.loads((report.PUBLIC / (day + "-input.json")).read_bytes())

        # A price conflict is distinct from a missing or corrupted episode.
        def spoil(mode):
            hist[mode]["ranges"][0][3] += 5

        spoil("square")
        packs, ruling = evidence.accept(day, index, self.runs[day], hist)
        self.assertEqual(ruling["primary"], "alternating")
        self.assertEqual(list(ruling["quarantined"]), ["square"])
        tables, _ = report.day_tables(day, packs, ruling)
        self.assertNotIn(b"square,", tables["cases.csv"])
        self.assertIn(b"alternating,", tables["cases.csv"])
        spoil("alternating")
        with self.assertRaises(grid_policy.RangeConflict):
            evidence.accept(day, index, self.runs[day], hist)
        with self.assertRaises(ValueError):
            evidence.accept(day, index, self.runs[day][:-1], hist)

    def test_path_replay_rejects_reset_and_free_carry(self):
        move = [1, 0, "wizard", [0, 0], [5, 5], 0, 1, 5, 5, [[5, 5]], [5], [0], None]
        second = [
            1,
            0,
            "wizard",
            [5, 5],
            [10, 10],
            1,
            0,
            20,
            20,
            [[10, 10]],
            [20],
            [1],
            "rogue",
        ]
        geo = {"ranges": [[15, 15, 0, 20, 1]], "moves": [move, second]}
        self.assertEqual(audit.geometry("2A", "alternating", geo), (1, 2))
        second[5] = 0
        with self.assertRaises(grid_policy.RangeConflict):
            audit.geometry("2A", "alternating", geo)
        second[5] = 1
        second[10] = [10]
        with self.assertRaises(grid_policy.RangeConflict):
            audit.geometry("2A", "alternating", geo)

    def test_unresolved_casualties_and_three_actual_arrivals(self):
        continuation = [
            r["observation"] for r in self.runs["2A"] if "prior" in r["observation"]
        ]
        self.assertEqual(len(continuation), 12)
        self.assertEqual(sum(r["now"] > 144 for r in continuation), 6)
        self.assertEqual(
            sorted(
                e["at"]
                for r in continuation
                for e in r["events"]
                if e["action"] == "aid-set-down" and e["reason"] == "safety"
            ),
            [186, 199, 228],
        )
        q, r = self.record(
            "2A",
            lambda q, r: r["now"] > 144
            and any(x["action"] == "aid-lift" for x in r["events"]),
        )
        self.assertIn("H", score.observation(q, r)[0])
        lift = next(t for t in r["events"] if t["action"] == "aid-lift")
        lift["weight"] = lift["capacity"] * 3
        with self.assertRaises(ValueError):
            audit.check(q, r)
        q, r = self.record("2A", lambda q, r: r["now"] > 144 and r["gap"])
        self.assertIn("S", score.observation(q, r)[0])

    def test_workshop_does_not_backdate_or_cast_across_rooms(self):
        q, r = self.record(
            "4D",
            lambda q, r: any(
                x["type"] == "aid-heal" and x["rank"] == 9 for x in r["events"]
            ),
        )
        e = next(x for x in r["events"] if x["type"] == "aid-heal" and x["rank"] == 9)
        audit.check(q, r)
        e["portions"][0][-1] = "11c"
        with self.assertRaises(ValueError):
            audit.check(q, r)
        q, r = self.record("4D", lambda q, r: bool(r["withdrawal"]["arrivals"]))
        r["withdrawal"]["arrivals"][0]["at"] = 30
        with self.assertRaises(ValueError):
            audit.check(q, r)

    def test_actual_interruption_and_final_outcomes(self):
        q, r = self.record(
            "4D",
            lambda q, r: any(
                x[1] == "Mass Heal" and x[2] == "countered" for x in r["reactions"]
            ),
        )
        reaction = next(
            x for x in r["reactions"] if x[1] == "Mass Heal" and x[2] == "countered"
        )
        r["paid"].append([reaction[0], "cleric", reaction[4], 9, "Mass Heal"])
        with self.assertRaisesRegex(ValueError, "interrupted"):
            audit.check(q, r)
        with (report.PUBLIC / "4D-groups.csv").open(encoding="utf-8-sig") as f:
            conditions = {
                (x["order"], x["secondSeat"]): x
                for x in csv.DictReader(f)
                if x["setting"] == "near"
            }
        candidate = conditions["mass", "Cleric"]
        other = conditions["mass", "Ref"]
        self.assertEqual(
            [
                candidate[k]
                for k in (
                    "partySafe",
                    "spentNinth",
                    "counteredCare",
                    "disabledAndOnTime",
                )
            ],
            ["59", "22", "2", "54"],
        )
        self.assertEqual(
            [
                other[k]
                for k in ("onTime", "aliveOnTime", "partySafe", "disabledAndOnTime")
            ],
            ["61", "54", "59", "39"],
        )

    def test_all_down_is_not_an_automatic_loss_or_win(self):
        def get(rule):
            return self.record(
                "4A",
                lambda q, r: q["seed"] == 23679217
                and q["opening"] == "heal"
                and q["plan"] == "care"
                and q["mode"] == rule,
            )

        main, current = get("square")
        other, trace = get("alternating")
        self.assertFalse(score.observation(main, current)[1]["delivered"])
        outcome = score.observation(other, trace)[1]
        self.assertTrue(
            all(
                outcome[k]
                for k in ("allZero", "rose", "deliveredAfterZero", "dragonHelpAfter")
            )
        )
        self.assertEqual(
            [e["round"] for e in trace["events"] if e["kind"] == "crystal-handoff"],
            [13],
        )
        self.assertFalse(trace["views"][0]["delivered"])
        trace["custody"][0]["holder"] = None
        with self.assertRaises(ValueError):
            audit.check(other, trace)

    def test_no_spurious_attribution_to_changed_plan(self):
        how = score.comparisons("4A", "mass", "care", False, 1)
        self.assertIn(("reference", ("4A", "mass", "care", True, 1)), how)
        self.assertIn(("opening-heal", ("4A", "heal", "care", False, 1)), how)
        self.assertFalse(
            any(
                k == "reference"
                for k, r in score.comparisons("4A", "heal", "care", False, 1)
            )
        )
        self.assertEqual(score.comparisons("4D", "near", "care", True, 3), [])
