import csv
import json
import unittest
from copy import deepcopy
from unittest.mock import patch

from strength import table_preview
from strength.adventure import (
    grid_policy,
    recognition_sources,
    threshold_pairing,
)
from strength.adventure import threshold_audit as audit
from strength.adventure import threshold_report as report


def read(label):
    with (report.PUBLIC / (label + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class Threshold(unittest.TestCase):
    def test_columns_and_rule(self):
        result = report.verify()
        self.assertEqual(result["grid"], {"primary": "square", "quarantined": {}})
        self.assertFalse(result["rankEligible"])
        self.assertEqual(result["runs"]["gate"], 1300)
        self.assertEqual(result["runs"]["edge"], 650)
        self.assertEqual(result["runs"]["aligned"], len(threshold_pairing.selected()))

    def test_equal_denominators(self):
        series = {}
        for row in read("episodes"):
            opening = report.key(row)
            cases = series.setdefault(opening, {})
            self.assertNotIn(row["order"], cases)
            cases[row["order"]] = row
        self.assertEqual(len(series), 1024)
        for k, choices in series.items():
            self.assertEqual(
                set(choices),
                set(
                    report.CORE + report.SMALL if (k[-1] - 1) % 8 == 0 else report.CORE
                ),
            )
            a = choices["through"]
            for name in report.CORE:
                b = choices[name]
                for column in ("first", "arrived"):
                    self.assertEqual(a[column], b[column])
                self.assertEqual(
                    int(b["installed"]) - int(a["installed"]),
                    int(b["gain"]) - int(b["loss"]),
                )
                if b["arrived"] == "1" and name != "through":
                    self.assertEqual(int(b["timeAtGate"]) - int(a["timeAtGate"]), 6)
                    self.assertEqual(b["spentAtGate"], "5")
                    self.assertEqual(b["interveningHits"], "0")
                    self.assertEqual(
                        int(b["debit"]) - int(a["debit"]), 0 if "edge" in name else 6
                    )
                if b["arrived"] == "0":
                    self.assertEqual(b["installed"], "0")
            for column in (*report.METRICS, "hitTape", "sporeTape", "endHP"):
                self.assertEqual(choices["wait"][column], choices["dodge"][column])
        for m, normal, paused in (("square", 74, 62), ("alternating", 50, 101)):
            groups = [g for k, g in series.items() if k[0] == m]
            self.assertEqual(len(groups), 512)
            self.assertEqual(
                sum(int(g["through"]["installed"]) for g in groups), normal
            )
            self.assertEqual(sum(int(g["wait"]["installed"]) for g in groups), paused)

    def test_dodge_changes_no_roll_before_contact(self):
        intro = next(
            report.archive.restore(
                recognition_sources.signed(report.PUBLIC, "gate"), "gate"
            )
        )
        k, _, r = intro
        a = deepcopy(r)
        a["route"]["pause"]["resumed"]["at"] -= 6
        with self.assertRaisesRegex(ValueError, "early turn"):
            audit.approach(k[0], k[-1], a)
        a = deepcopy(r)
        a["carrierTest"]["room"]["arrived"]["spent"] = 0
        with self.assertRaises(grid_policy.RangeConflict):
            audit.approach(k[0], k[-1], a)
        a = deepcopy(r)
        a["route"]["join"]["hero"] += 1
        with self.assertRaisesRegex(ValueError, "B12 order"):
            audit.spore(k[0], a, False)

    def test_no_hidden_corner_or_free_action(self):
        for grid in grid_policy.MODES:
            a, b = audit.sight(grid)
            self.assertTrue(a[2][-1] and b[2][-1])
            self.assertFalse(any(a[3] + b[3]))
        k, _, r = next(
            report.archive.restore(
                recognition_sources.signed(report.PUBLIC, "edge"), "edge"
            )
        )
        fake = deepcopy(r)
        check = next(
            x for x in fake["carrierTest"]["room"]["events"] if x["op"] == "edge-check"
        )
        check["exposed"] = [150, 110, 0]
        with self.assertRaisesRegex(ValueError, "sight"):
            audit.approach(k[0], "edge", fake)

    def test_alarm_is_separate(self):
        rows = [r for r in read("groups") if r["order"] in report.ALARM]
        self.assertEqual(len(rows), 48)
        self.assertTrue(all(x["n"] == "8" for x in rows))
        self.assertTrue(
            any(int(x["dexAdvantages"]) for x in rows if x["order"] == "evade")
        )
        self.assertTrue(
            all(int(x["dexAdvantages"]) == 0 for x in rows if x["order"] != "evade")
        )
        self.assertFalse(any(int(x["firstWindow"]) for x in rows))

    def test_paid_defence_does_not_grant_delivery(self):
        group = read("groups")
        self.assertEqual(
            [
                sum(int(v["nextTurn"]) for v in group if v["order"] == mode)
                for mode in ("idle", "evade")
            ],
            [84, 87],
        )
        self.assertEqual(
            [
                sum(int(v["installed"]) for v in group if v["order"] == mode)
                for mode in ("idle", "evade", "assess")
            ],
            [4, 4, 26],
        )

    def test_no_optimization_over_outcomes(self):
        data = table_preview.dataset()
        self.assertEqual(len(data["threshold"]), 16)
        for k, table in data["threshold"].items():
            self.assertEqual(set(table), set(report.CORE))
            self.assertEqual(
                table["through"]["installed"],
                data["recognition"][k]["aware"]["installed"],
            )
        with (
            patch.object(table_preview, "sha", return_value="changed"),
            self.assertRaises(ValueError),
        ):
            table_preview.threshold(report.PUBLIC, data["recognition"])

    def test_every_change_has_a_draw(self):
        rows = read("seeds")
        self.assertEqual(len(rows), 1300)
        self.assertEqual(len({(*report.key(r), r["order"]) for r in rows}), len(rows))
        self.assertEqual(
            {(*report.key(r), r["order"]) for r in rows if r["activated"] == "1"},
            threshold_pairing.selected(),
        )
        self.assertTrue(
            all(x["calendar"] == x["aligned"] for x in rows if x["activated"] == "0")
        )
        meta = json.loads((report.PUBLIC / "summary.json").read_bytes())
        self.assertEqual(
            sum(int(x["activated"]) for x in rows), meta["runs"]["aligned"]
        )

    def test_early_look_can_fail(self):
        samples = read("positions")
        self.assertEqual(len(samples), 25)
        self.assertTrue(
            all(a["before"] == a["at"] and a["beyond"] == "1" for a in samples)
        )
        self.assertEqual(sum(int(a["before"]) for a in samples), 10)
        cases = read("episodes")
        for row in cases:
            if row["order"] not in report.MIDDLE:
                continue
            self.assertEqual(
                int(row["missedChecks"]),
                int(row["order"] == "middle-wait" and row["arrived"] == "1"),
            )
            self.assertEqual(row["arrived"], row["checked"])

    def test_only_reachable_attacks(self):
        from strength.adventure.threshold_pursuit import close

        path = close("square", (240, 95, 0), (250, 90, 0), (240, 80, 10))
        self.assertEqual(path["feet"], 5)
        self.assertIsNone(
            close("alternating", (240, 100, 0), (235, 75, 0), (225, 65, 10))
        )
        self.assertIsNone(close("square", (240, 95, 0), (250, 90, 0), (250, 140, 10)))
        chases = read("pursuit")
        self.assertEqual(len(chases), 32)
        self.assertTrue(
            all(
                int(r["feet"]) <= 40 and int(r["recharge"]) < 5 and int(r["slams"]) > 0
                for r in chases
            )
        )

    def test_actual_guide_and_guard(self):
        walkers = read("walkers")
        self.assertEqual(len(walkers), 2048)
        self.assertEqual(
            sum(int(x["eligible"]) for x in walkers if x["order"] == "edge"), 140
        )
        observed = {
            (r["grid"], r["carrier"], r["seed"], r["order"]): r["installed"]
            for r in walkers
        }
        self.assertEqual(len(observed), 2048)
        for r in read("episodes"):
            if r["order"] not in report.SOLVED:
                self.assertEqual([r[n] for n in report.REFERENCES], [""] * 4)
                continue
            for kind, label in (("rogue", "guide"), ("cleric", "guard")):
                self.assertEqual(
                    r[label], observed[r["grid"], kind, r["seed"], r["order"]]
                )
                self.assertEqual(
                    int(r["net" + label.title()]), int(r["installed"]) - int(r[label])
                )

    def test_remaining_failures_involve_an_extra_recharge(self):
        altered = [
            x
            for x in read("seeds")
            if x["grid"] == "square"
            and x["order"] == "wait"
            and x["aligned"] != x["baseline"]
        ]
        self.assertEqual(len(altered), 2)
        self.assertEqual({x["seed"] for x in altered}, {"366412020", "326412008"})
        self.assertTrue(
            all(
                x["roomSame"] == "1" and x["sporeSame"] == "0" and x["baseline"] == "1"
                for x in altered
            )
        )
        trials = read("groups")
        direct = {
            m: sum(
                int(x["installed"])
                for x in trials
                if x["grid"] == m and x["order"] == "paired-wait"
            )
            for m in grid_policy.MODES
        }
        self.assertEqual(direct, {"square": 72, "alternating": 110})
