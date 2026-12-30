import unittest
from copy import deepcopy
from fractions import Fraction

from strength import wagon_view
from strength.adventure import wagon_audit as audit
from strength.adventure import wagon_report as paper
from strength.adventure import wagon_runs as runs
from strength.adventure import wagon_street as street
from strength.adventure.chain_catalog import read


class WagonTests(unittest.TestCase):
    def test_source_versions(self):
        self.assertEqual(runs.ed.sources(), paper.json.loads((paper.HERE / "wagon_sources.json").read_text()))
        self.assertEqual(street.inputs(), paper.json.loads((paper.HERE / "wagon_town.json").read_text()))
        self.assertEqual(read(*runs.ed.RULES["ox"])["str"], 18)
        self.assertIn("after they rest", read(*runs.ed.RULES["tip"]))
        self.assertIn("sunup to sundown", read(*runs.ed.RULES["shop"]))

    def test_cleared_junction_is_not_delivery(self):
        h = {
            "cargo": {"lb": 2000, "wagon": 400, "draft": 10800, "legal": True},
            "legs": [
                {
                    "from": "approach",
                    "to": "junction",
                    "driver": "cleric",
                    "at": 6,
                    "roster": [*audit.TEAM, "cleric"],
                }
            ],
            "receipts": [],
            "received": None,
            "activity": [
                [
                    6,
                    "cleric",
                    "travel-party",
                    "transfer",
                    "approach",
                    "junction",
                    [{"id": "supply-wagon", "units": 400}, {"id": "provisions", "units": 2000}],
                ]
            ],
            "endpoints": [
                ["ox-a", "junction", None],
                ["ox-b", "junction", None],
                ["provisions", "junction", "supply-wagon"],
                ["supply-wagon", "junction", None],
                ["barthen", "village", None],
            ],
        }
        audit.record_cargo(h, None)
        with self.assertRaises(ValueError):
            audit.record_cargo(h, True)
        a = deepcopy(h)
        a["legs"][0]["roster"].remove("ox-b")
        with self.assertRaises(ValueError):
            audit.record_cargo(a, None)
        b = deepcopy(h)
        b["legs"][0]["driver"] = "warlock"
        with self.assertRaises(ValueError):
            audit.record_cargo(b, None)

    def test_only_exposed_parties_face_new_decisions(self):
        x = {"checkpoint": {"openH6": True, "bolted": []}}
        self.assertTrue(runs.active(x, "missing"))
        self.assertTrue(runs.active(x, "alert"))
        self.assertFalse(runs.active(x, "quiet"))
        x["checkpoint"]["bolted"] = ["road-goblin-2"]
        self.assertTrue(runs.active(x, "quiet"))
        self.assertFalse(runs.active(x, "missing"))
        for name in ("missing", "alert", "quiet"):
            self.assertEqual(runs.query({}, name)["freight"]["order"], "deliver")

    def test_each_side_uses_its_own_information(self):
        self.assertEqual(paper.route("news", location=False, tracks=True), "deliver")
        self.assertEqual(paper.route("signs", location=False, tracks=True), "pursue")
        self.assertEqual(paper.route("news", location=True, tracks=False), "pursue")
        one = {
            "grid": "square",
            "level": 1,
            "side": "ref",
            "seed": 5,
            "informed": 1,
            "tracks": 0,
            "won": 1,
            "preface": "same",
        }
        rows = [dict(one, arm="deliver", escort=1), dict(one, arm="pursue", escort=0)]
        self.assertEqual([r["escort"] for r in paper.policy_rows(rows)], [0, 0])
        rows[-1]["preface"] = "drift"
        with self.assertRaises(ValueError):
            paper.policy_rows(rows)

    def test_extra_recovery_is_not_free(self):
        with self.assertRaises(ValueError):
            audit.rest_and_travel(
                {"rests": [{"crew": ["wizard"], "from": 0, "last": -14400}], "legs": []},
                {"q": {"level": 1}},
                "full",
            )
        leg = {
            "from": "junction",
            "to": "village",
            "seconds": 14400,
            "spent": 28800,
            "delta": 14400,
            "roster": ["wizard"],
            "driver": None,
            "at": 14400,
        }
        with self.assertRaises(ValueError):
            audit.rest_and_travel({"rests": [], "restored": [], "legs": [leg]}, {"q": {"level": 1}}, "full")

    @classmethod
    def setUpClass(cls):
        cls.book = paper.public()
        cls.totals = paper.prior.data(paper.PUBLIC / "teams.csv")
        cls.pairs = paper.prior.data(paper.PUBLIC / "paired.csv")

    def test_weights_and_counts(self):
        self.assertFalse(self.book["rankEligible"])
        for row in self.totals:
            self.assertEqual(int(row["safe"]) + int(row["unknown"]) + int(row["dead"]), 4 * int(row["n"]))
            self.assertEqual(int(row["total"]), 3 * int(row["cargo"]) + int(row["escort"]))
            self.assertLessEqual(int(row["uncertain"]) + int(row["total"]), 4 * int(row["n"]))
            if row["arm"] in ("deliver", "quiet", "missing", "alert", "evening", "morning"):
                self.assertEqual(row["cargo"], row["won"])
                self.assertEqual(row["cargo"], row["earlyCargo"])
            if row["arm"] == "camp":
                self.assertEqual(row["h6day1"], "0")
        for row in self.pairs:
            self.assertLessEqual(int(row["low"]), int(row["totalNet"]))
            self.assertGreaterEqual(int(row["high"]), int(row["totalNet"]))
            self.assertEqual(
                Fraction(int(row["totalNet"]), 4),
                Fraction(int(row["cargoNet"]) * 3 + int(row["escortNet"]), 4),
            )

    def test_rebuild_comparisons_from_log(self):
        rows = paper.prior.data(paper.PUBLIC / "entries.csv.gz")
        for r in rows:
            for k in ("level", "seed", *paper.NUM):
                r[k] = int(r[k])
        for table, key in zip(paper.summarize(rows), ("teams", "paired", "changes"), strict=True):
            expected = paper.prior.data(paper.PUBLIC / (key + ".csv"))
            self.assertEqual(
                [{k: ("" if v is None else str(v)) for k, v in t.items()} for t in table], expected
            )
        with self.assertRaises(ValueError):
            paper.summarize([*rows, rows[0]])
        offered = [
            (r["source"], r["execution"])
            for r in paper.policy_rows([r for r in rows if r["arm"] in paper.EXECUTED])
        ]
        self.assertEqual(offered, [(r["source"], r["execution"]) for r in rows if r["arm"] in paper.OPTIONS])

    def test_delivery_and_rescue_can_separate(self):
        fixed = [r for r in self.totals if r["part"] == "all" and r["grid"] == self.book["primary"]]
        self.assertTrue(any(int(r["alone"]) > 0 for r in fixed if r["arm"] == "pursue"))
        self.assertTrue(
            any(
                int(r["streetLost"]) > 0 and int(r["cargo"]) > int(r["escort"])
                for r in fixed
                if r["arm"] == "evening"
            )
        )
        self.assertTrue(all(r["watch"] == "0" for r in fixed if r["arm"] == "deliver"))
        self.assertTrue(
            all(int(r["h6"]) == int(r["watch"]) + int(r["alert"]) for r in fixed if r["arm"] == "missing")
        )
        self.assertTrue(all(r["alert"] == "0" for r in fixed if r["arm"] == "quiet"))

    def test_page(self):
        self.assertEqual(wagon_view.PAGE.read_bytes(), wagon_view.render())

    def test_extra_knowledge_and_conditional_margins(self):
        rows = paper.prior.data(paper.PUBLIC / "choices.csv")
        for t in self.pairs:
            if t["part"] != "all" or t["arm"] not in paper.OPTIONS:
                continue
            observed = [v for v in rows if all(v[k] == t[k] for k in ("level", "arm", "grid"))]
            self.assertEqual(sum(int(v["n"]) for v in observed), 256)
            for f in ("total", "cargo", "escort"):
                self.assertEqual(sum(int(v[f]) for v in observed), int(t[f + "Net"]))
            for f in ("low", "high"):
                self.assertEqual(sum(int(v[f]) for v in observed), int(t[f]))

    def test_only_the_party_that_really_marches_can_reach_h6(self):
        rows = [r for r in self.totals if r["arm"] in ("evening", "morning") and r["part"] == "all"]
        self.assertEqual(
            sum(int(r["smaller"]) for r in rows),
            sum(int(r["openSnare"]) + int(r["reachedThree"]) for r in rows),
        )
        self.assertGreater(sum(int(r["savedThree"]) for r in rows), 0)
        self.assertGreater(sum(int(r["handed"]) for r in rows), 0)
        self.assertGreater(sum(int(r["torch"]) for r in rows), 0)
        for r in rows:
            self.assertLessEqual(int(r["savedThree"]), int(r["reachedThree"]))

    def test_identical_first_day_intel_and_recovered_route(self):
        rows = paper.prior.data(paper.PUBLIC / "entries.csv.gz")
        by_key = {(t["side"], t["grid"], t["level"], t["seed"], t["arm"]): t for t in rows}
        for key, t in by_key.items():
            if key[-1] != "camp":
                continue
            other = by_key[(*key[:-1], "deliver")]
            self.assertTrue(
                all(t[f] == other[f] for f in ("escort", "h6", "parley", "preface", "slots", "dead", "open"))
            )
