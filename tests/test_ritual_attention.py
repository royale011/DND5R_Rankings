import json
import unittest
from collections import Counter, defaultdict

from strength import attention_view
from strength.adventure import daystart_report, ritual_verify
from strength.adventure import ritual_results as report
from strength.adventure import ritual_trials as t
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.sortie_results import rows
from strength.adventure.validation import digest


class Information(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.public()
        cls.rolls = rows(report.PUBLIC / "scenes.csv.gz")
        cls.model = attention_view.model()

    def test_scoped_source_and_assignment(self):
        self.assertFalse(self.meta["basis"]["rankEligible"])
        self.assertEqual(
            (self.meta["compared"], self.meta["controls"], self.meta["pickup"]), (12264, 2920, 1339)
        )
        for ptr, h in report.PRIOR:
            self.assertEqual(digest(report.read("adventure/adventure-veor.json", ptr)), h)
        profile, _ = t.sides.ordinary()
        self.assertEqual(profile["profile"]["hp"], 122)
        self.assertEqual(profile["profile"]["save"], [1, 2, 2, 2, 2, 2])
        self.assertFalse(profile["profile"]["slots"])
        self.assertEqual(len(self.meta["children"]), 20)

    def test_real_route_before_targeting(self):
        openings = rows(report.PUBLIC / "approach.csv")
        self.assertEqual(len(openings), 720)
        by = defaultdict(set)
        for x in openings:
            if int(x["entered"]):
                by[x["arm"]].add(x["seed"])
                who = "Wizard" if x["arm"] == "Bard" else "Bard"
                self.assertEqual(x["foreseen"], who)
            if x["arm"] == "Bard":
                self.assertEqual((x["speaker"], int(x["floor"]), int(x["bonus"])), ("Rogue", 10, 6))
        self.assertEqual([len(by[k]) for k in t.ARMS], [60, 60, 52, 60, 60])
        self.assertFalse(by["Bard"] - by["full"])

    def test_reconcile_each_roll_and_slot(self):
        seen = set()
        results = defaultdict(Counter)
        for x in self.rolls:
            key = tuple(x[k] for k in ("arm", "plan", "mode", "enemy"))
            self.assertNotIn((*key, x["seed"]), seen)
            seen.add((*key, x["seed"]))
            for part in ("all", x["part"]):
                results[*key, part].update({f: int(x[f]) for f in report.FIELDS})
            self.assertEqual(int(x["won"]) - int(x["before"]), int(x["saved"]) - int(x["lost"]))
            self.assertEqual(int(x["strict"]), int(x["mode"] == "observe"))
            self.assertLessEqual(int(x["strictWon"]), int(x["won"]))
            self.assertLessEqual(int(x["hired"]), int(x["won"]))
            if x["mode"] in ("observe", "names", "order", "draw", "near"):
                self.assertEqual(x["warnings"], "0")
        for row in rows(report.PUBLIC / "summary.csv"):
            key = tuple(row[k] for k in ("arm", "plan", "mode", "enemy", "part"))
            self.assertEqual(results.pop(key), Counter({k: int(row[k]) for k in report.FIELDS}))
        self.assertFalse(results)

    def test_dropped_chime_can_be_taken_but_is_not_a_free_win(self):
        team = self.model["teams"]
        x = team["sight/rotten-fate/all/full/both"]
        self.assertEqual((x["won"], x["hands"], x["saved"]), (58, 45, 42))
        self.assertEqual(team["sight/rotten-fate/all/full/observe"]["won"], 12)
        self.assertEqual(team["sight/rotten-fate/all/full/order"]["won"], 52)
        self.assertEqual(team["sight/rotten-fate/all/full/draw"]["won"], 45)
        for k, v in team.items():
            if k.endswith("/names"):
                a = team[k[:-5] + "observe"]
                self.assertEqual((a["won"], a["hands"], a["ties"]), (v["won"], v["hands"], v["ties"]))

    def test_no_remote_pickup_or_two_objects_on_one_turn(self):
        x = {
            "risk": {
                "end": [[1, False]] * 4,
                "events": [{"kind": "dropped-to-zero", "id": "Rogue", "at": 4}],
            },
            "ch": {"id": "Bard"},
            "sleep": {"at": 8},
            "custody": [
                {
                    "kind": "dropped-item",
                    "at": 4,
                    "item": "chime",
                    "id": "Rogue",
                    "room": "center",
                    "depth": 5,
                },
                {
                    "kind": "picked-item",
                    "item": "chime",
                    "at": 9,
                    "id": "Bard",
                    "owner": "Rogue",
                    "room": "center",
                    "round": 2,
                    "ground": 5,
                    "stand": 0,
                    "before": 20,
                    "feet": 10,
                    "speed": 30,
                    "depth": 10,
                },
            ],
        }
        ritual_verify.recovery(x)
        for k, v in (("room", "other"), ("ground", 0), ("feet", 31), ("at", 6), ("owner", "Bard")):
            y = {**x, "custody": [x["custody"][0], {**x["custody"][-1], k: v}]}
            self.assertRaises(ValueError, ritual_verify.recovery, y)
        x["risk"]["events"].append({"kind": "dropped-to-zero", "id": "Bard", "at": 10})
        x["custody"] += [
            {**x["custody"][0], "at": 10, "id": "Bard"},
            {**x["custody"][1], "at": 10, "owner": "Bard"},
        ]
        self.assertRaises(ValueError, ritual_verify.recovery, x)

    def test_margins_are_matched_not_subtracted_across_entry_sets(self):
        v = self.model["pairs"]["sight/rotten-fate/all/Bard/observe"]
        self.assertEqual(
            [v[k] for k in ("left", "right", "both", "wonFull", "wonRef", "allOriginal", "allOther")],
            [60, 52, 52, 11, 11, 12, 11],
        )
        effects = [r for r in rows(report.PUBLIC / "effects.csv") if r["part"] == "all"]
        self.assertEqual(len(effects), 136)
        self.assertEqual(sum(int(r["opposite"]) for r in effects), 11)
        self.assertEqual(sum(int(r["repeat"]) * int(r["opposite"]) for r in effects), 2)
        for x in effects:
            self.assertEqual(int(x["originalChange"]) - int(x["otherChange"]), int(x["netChange"]))
        self.assertEqual(
            rows(report.PUBLIC / "history.csv")[:-1], rows(daystart_report.PUBLIC / "history.csv")
        )

    def test_other_days_and_sealed_order_experiments(self):
        for name, field in [("temple", "files"), ("workshop", "tables")]:
            meta = json.loads((report.PUBLIC / (name + ".json")).read_bytes())
            self.assertFalse(meta["rankEligible"])
            for f, h in meta["code"].items():
                self.assertEqual(sha((report.HERE / f).read_bytes()), h)
            for path, n, h in meta[field]:
                self.assertEqual(sha((report.PUBLIC / path).read_bytes()), h)
                self.assertEqual(len(rows(report.PUBLIC / path)), n)
        for g in meta["files"].values():
            self.assertEqual(g["grid"], {"primary": "square", "quarantined": {}})
        checks = rows(report.PUBLIC / "scope.csv")
        self.assertEqual(
            {r["card"].split(".")[0] for r in checks if r["card"][0].isdigit()},
            {str(n) + item for n in range(1, 5) for item in "ABCDE"},
        )
        for r in checks:
            self.assertEqual(sha((ROOT / r["path"]).read_bytes()), r["sha256"])
        self.assertEqual(len(checks), 26)

    def test_workshop_order_changed_without_changing_the_goals(self):
        x = rows(report.PUBLIC / "reinforcements.csv")
        for row in x:
            self.assertEqual(row["changedGoal"], "0")
            self.assertEqual(row["changedDeath"], "0")
            self.assertEqual((row["beforeLow"], row["beforeHigh"]), (row["afterLow"], row["afterHigh"]))
            if row["part"] == "all":
                self.assertEqual(int(row["n"]), 128)
                self.assertEqual(int(row["tieRounds"]), 26 if row["who"] == "Cleric" else 9)

    def test_temple_old_and_controlled_streams(self):
        x = {
            (r["variant"], r["mode"]): r
            for r in rows(report.PUBLIC / "temple_summary.csv")
            if r["part"] == "all"
        }
        self.assertEqual(len(x), 6)
        self.assertEqual(
            [x["assault", "base"][k] for k in ("choices", "ClericTarget", "switched")], ["857", "467", "258"]
        )
        for (plan, mode), r in x.items():
            self.assertEqual(int(r["scoreChange"]), 0)
            self.assertEqual(int(r["partyChange"]), 104 if plan == "assault" else 123)
            if mode == "draw":
                self.assertEqual(int(r["switched"]), 0)

    def test_final_drop_and_initial_drop_are_distinct(self):
        facts = json.loads((report.PUBLIC / "drops.json").read_bytes())
        self.assertEqual(facts["parent"], digest(self.meta))
        self.assertEqual(facts["code"], sha((report.HERE / "ritual_drops.py").read_bytes()))
        self.assertEqual(facts["file"][2], sha((report.PUBLIC / "drops.csv").read_bytes()))
        records = [x for x in rows(report.PUBLIC / "drops.csv") if x["mode"] == "both"]
        self.assertEqual(len(records), 45)
        self.assertEqual(
            [sum(int(x[k]) for x in records) for k in ("firstClose", "close", "earlier", "laterTurn")],
            [42, 41, 43, 1],
        )
        (revisit,) = [x for x in records if x["recoveries"] == "1"]
        self.assertEqual(
            [revisit[k] for k in ("seed", "firstFeet", "feet", "by")], ["100771014", "5", "30", "Wizard"]
        )
        self.assertLess(int(revisit["firstDrop"]), int(revisit["drop"]))

    def test_local_page_is_reproducible(self):
        self.assertEqual(attention_view.PAGE.read_bytes(), attention_view.render())
        self.assertEqual(len(self.model["pairs"]), 504)
