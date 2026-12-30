import copy
import json
import subprocess
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import expedition_diagnostic as analytic
from strength.adventure import expedition_review as check
from strength.adventure import expedition_supply as stock
from strength.adventure import gatehouse

run = check.run


class Supply(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = stock.catalog()
        cls.study = stock.study(cls.catalog)

    def test_one_starting_option_no_gold_alternative(self):
        group = stock.party(self.catalog)
        self.assertEqual(group["cash"], 3500)
        self.assertEqual(group["contents"]["Rope"], 1)
        self.assertEqual(group["contents"]["Rations"], 12)
        self.assertEqual(group["contents"]["Waterskin"], 1)
        p = self.study["plans"]
        self.assertEqual((p["basic"]["cash"], p["hills"]["cash"]), (1860, 1560))
        self.assertEqual(p["hills"]["lb"], [202, 207.5])
        self.assertEqual(p["hills"]["stock"]["Rope"], 2)
        self.assertEqual(p["thin"]["stock"]["Rope"], 1)
        self.assertTrue(p["dry"]["exceedsPartyCapacity"])
        self.assertEqual(p["dry"]["stock"]["Waterskin"], 64)

    def test_terrain_and_no_hidden_task(self):
        for label in ["shaft", "boss", "area7", 10]:
            with self.assertRaises(ValueError):
                stock.departure(self.catalog, terrain=[label])
        with self.assertRaises(ValueError):
            stock.departure(self.catalog, terrain=(), spent=3501)
        with self.assertRaises(TypeError):
            stock.departure(self.catalog, terrain=["hills"], depth=80)
        self.assertEqual(
            stock.departure(self.catalog, terrain=["ruins", "hills"]),
            self.study["plans"]["hills"],
        )
        roster = self.study["comparison"]
        self.assertEqual(len(roster), 13)
        self.assertEqual(sum(v["base"]["stock"]["Rope"] for v in roster.values()), 8)
        self.assertTrue(all(v["hills"]["stock"]["Rope"] == 2 for v in roster.values()))

    def test_hearing_single_group_and_sensitivity(self):
        self.assertEqual(analytic.audible(40, 5), F(5, 12))
        self.assertEqual(analytic.audible(40, 10), F(11, 12))
        self.assertEqual(analytic.clean_pass(True), 1)
        self.assertEqual(analytic.clean_pass(False), F(30, 31))
        for d in (40, 80, 100, 105, 125):
            p = analytic.compare(d)
            self.assertEqual(F(p["downOnly"]) > F(p["both"]), d <= 100)
        self.assertFalse(analytic.geometry()["usableAsFixedPosition"])


class Record(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.info = check.verify()
        cls.rows = {
            (r["choice"], r["seed"], r["plan"]): r
            for r in check.read(check.REPORT / "traces.jsonl")
        }
        cls.plans = json.loads((check.REPORT / "version.json").read_bytes())["policies"]

    def test_one_kit_is_not_a_remote_heal(self):
        key = "ordinary", 2467228
        a, b, c = (self.rows[key + (p,)] for p in ("withKit", "holdKit", "noKit"))
        self.assertEqual(a["supplies"]["medical"]["remaining"], 9)
        self.assertEqual(b["supplies"]["medical"]["remaining"], 10)
        self.assertTrue(a["alert"]["patient"]["stable"])
        self.assertEqual(a["alert"]["patient"]["hp"], 0)
        self.assertTrue(b["alert"]["patient"]["dead"] and c["alert"]["patient"]["dead"])
        self.assertFalse(a["withdrawal"])
        trial = copy.deepcopy(a)
        trial["alert"]["aid"][0]["by"] = "cleric"
        with self.assertRaises(ValueError):
            check.check_contact(trial, self.plans["withKit"])

    def test_interruptions_life_transfer_and_spell_payment(self):
        a = self.rows["ordinary", 2255049, "silence"]
        self.assertEqual(a["quiet"]["from"] - a["quiet"]["start"], 606)
        self.assertEqual(a["final"][1]["slots"], [4, 2])
        self.assertTrue(a["withdrawal"])
        b = copy.deepcopy(a)
        b["passages"].pop()
        with self.assertRaises(ValueError):
            check.check_scene(b, self.plans["silence"])
        b = copy.deepcopy(a)
        b["casts"][0]["route"] = "slot"
        with self.assertRaises(ValueError):
            check.check_magic(b, self.plans["silence"])
        c = self.rows["hurry", 2255027, "noStage"]
        self.assertGreaterEqual(len(c["falls"]), 3)
        self.assertGreaterEqual(
            sum(
                v["target"] == "cleric" for v in c["casts"] if v["spell"] == "Guidance"
            ),
            3,
        )

    def test_repeated_slips_with_a_paid_heal(self):
        r = self.rows["hurry", 2255027, "treat"]
        self.assertEqual(
            [(v["before"], v["after"], v["rank"]) for v in r["treatments"]],
            [(8, 22, 1)],
        )
        bad = copy.deepcopy(r)
        bad["treatments"][0]["after"] = 24
        with self.assertRaises(ValueError):
            check.check_magic(bad, self.plans["treat"])

    def test_evidence_clock_and_terminal_bounds(self):
        self.assertEqual(check.limits.halves({"cleric"}, {"cleric"}, False), [0, 1])
        self.assertEqual(check.limits.halves(set(), {"cleric"}, False), [0, 0])
        self.assertEqual(
            check.limits.halves(set(check.CREW), {"cleric"}, False), [1, 1]
        )
        r = self.rows["ordinary", 2255049, "late"]
        self.assertEqual(check.limits.measures(r, check.MARKS)[:3], [[0, 0]] * 3)
        self.assertEqual(check.limits.measures(r, check.MARKS)[3], [1, 2])
        self.assertEqual(
            self.info["guards"]["movement-signal"]["react"]["acquired"], 12
        )

    def test_delayed_restock_and_alert(self):
        r = self.rows["react", 2255236, "late"]
        self.assertEqual(r["supplies"]["cash"], 360)
        self.assertEqual(len(r["rests"]), 7)
        self.assertEqual([x["at"] for x in r["guards"]["passed"]], [171000, 430200])
        self.assertEqual(
            self.rows["react", 2255236, "outfitted"]["guards"]["end"]["byStation"].get(
                "cave5", 0
            ),
            0,
        )
        bad = copy.deepcopy(r)
        bad["supplies"]["cash"] += 100
        with self.assertRaises(ValueError):
            check.check_budget(
                bad, self.plans["late"], self.info["supply"]["plans"]["basic"]
            )

    def test_addressed_replay_from_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = run.edition.build(root)
            version = json.loads((check.REPORT / "version.json").read_bytes())
            self.assertEqual(base.name, version["editions"]["ordinary"])
            cases = [
                {"choice": m, "seed": n, "plan": p}
                for m, n, p in (
                    ("ordinary", 2255049, "silence"),
                    ("ordinary", 2255049, "thwart"),
                    ("ordinary", 2467228, "withKit"),
                    ("hurry", 2255027, "noStage"),
                    ("ordinary", 2255259, "blocked"),
                )
            ]
            rows = list(
                map(
                    json.loads,
                    subprocess.check_output(
                        [*run.old.NODE, run.SCRIPT, base, "journey", json.dumps(cases)]
                    ).splitlines(),
                )
            )
            for r in rows[:-1]:
                self.assertEqual(r, self.rows[r["choice"], r["seed"], r["plan"]])
            x = rows[-1]
            self.assertEqual(x["alert"]["atBottom"], ["cleric"])
            self.assertEqual(x["interception"]["attempt"]["target"], "cleric")
            fixed = gatehouse.build(root / "repair", base, base.name, "movement")
            d = json.dumps([{"seed": 2467406, "choice": "hurry", "stage": "movement"}])
            row = json.loads(
                subprocess.check_output(
                    [*run.old.NODE, check.controls.SCRIPT, fixed, d]
                )
            )
            self.assertTrue(row["clear"] and row["delayed"] > 0)
