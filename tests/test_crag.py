"""The Cragmaw bargain is a conditional capability trial, never ranking input."""

import unittest
from copy import deepcopy
from unittest.mock import patch

from strength import crag_view
from strength.adventure import crag_audit as check
from strength.adventure import crag_results as result
from strength.adventure import crag_runs as sim
from strength.adventure import grid_policy


class Cragmaw(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.info = result.public()
        cls.trials = result.read(result.PUBLIC / "runs.csv.gz")
        cls.model = crag_view.model()

    def test_seal(self):
        self.assertFalse(self.info["rankEligible"])
        self.assertEqual(self.info["primary"], "square")
        self.assertTrue(all(not z["quarantined"] for z in self.info["geometry"].values()))
        self.assertEqual(len(self.trials), len(sim.VARIANTS) * 384)
        self.assertEqual(
            len({tuple(x[k] for k in ("group", "level", "seed", "grid")) for x in self.trials}),
            len(self.trials),
        )

    def test_sources(self):
        refs = result.crag_records.reviewed()
        for k in (
            "H3",
            "h6",
            "H7",
            "h8",
            "map",
            "movement",
            "influence",
            "Cunning Action",
            "Shield Spell",
            "Armor of Agathys",
        ):
            self.assertIn(k, refs)
        self.assertEqual([len(check.floors()[k]) for k in ("h7", "h8")], [42, 37])

    def test_anchors(self):
        mapped = {(x["level"], x["seed"]): x for x in result.read(result.PREVIOUS)}
        for r in self.trials:
            x = mapped[r["level"], r["seed"]]
            for k, v in (
                ("when", "replyAt"),
                ("previous", "refusedWin"),
                ("answered", "answered"),
                ("eligible", "available"),
            ):
                self.assertEqual(r[k], x[v])
            if r["delivered"] == "1":
                self.assertEqual(
                    (r["reason"], r["proof"], r["returned"], r["result"]), ("delivered", "1", "1", "yes")
                )
                self.assertLess(int(r["began"]), int(r["arrived"]))
                self.assertLessEqual(int(r["arrived"]), 86400)
            if r["reason"] == "mouth-open":
                self.assertEqual(r["result"], "open")

    def test_already_declined(self):
        rows = result.read(result.PUBLIC / "offers.csv")
        x = [r for r in rows if r["grid"] == "square" and r["group"] == "line-retry"]
        self.assertEqual(len(x), 100)
        self.assertEqual(
            [sum(int(r[k]) for r in x) for k in ("prior", "strict", "usual", "open", "ifAccepted")],
            [71, 12, 58, 100, 1],
        )
        self.assertEqual(sum(r["prior"] == r["usual"] == "1" for r in x), 53)
        for r in x:
            self.assertLessEqual(r["strict"], r["usual"])
        self.assertEqual(
            [(r["level"], r["seed"], r["prior"], r["strict"]) for r in x if r["ifAccepted"] == "1"],
            [("2", "113074038", "1", "1")],
        )

    def test_pre_and_post_cannot_sum(self):
        data = self.model["summary"]
        r = data["2/square/line"]
        self.assertEqual(
            [r[k] for k in ("answered", "delivered", "previous", "same", "onlyEarly", "onlyOld")],
            [93, 42, 26, 13, 29, 13],
        )
        self.assertEqual(data["2/square/line-retry"]["delivered"], 1)
        for row in self.trials:
            if row["group"] in ("line", "file", "stairs", "together"):
                self.assertEqual(int(row["overall"]), int(row["same"]) + int(row["onlyEarly"]))
                self.assertLessEqual(int(row["unknownEarly"]), int(row["onlyEarly"]))

    def test_precommitted(self):
        for n in range(5):
            self.assertEqual(result.select("hurt", n), n in (1, 2))
            self.assertEqual(result.select("ready", n), n >= 3)
            self.assertFalse(result.select("refuse", n))
            self.assertEqual(result.select("all", n), n > 0)
        with self.assertRaises(ValueError):
            result.select("bestAtEnd", 4)

    def test_costs(self):
        rows = self.model["prices"]
        self.assertEqual(
            [
                sum(rows[f"{lv}/square/line/{p}"]["delivered"] for lv in (1, 2))
                for p in ("promise", "twenty", "statue", "all-loot", "high", "counter", "hostile")
            ],
            [51, 51, 51, 51, 0, 36, 25],
        )
        for k, r in rows.items():
            self.assertLessEqual(r["delivered"], r["agreed"])
            self.assertLessEqual(r["agreed"], r["n"])
            if k.endswith("/high"):
                self.assertEqual(r["test"], 0)

    def test_no_price_changes_before_delivery(self):
        x = {
            "log": [{"type": "presented", "time": 1}, {"type": "promise"}],
            "moves": [],
            "steps": [],
            "pays": [],
            "reason": "delivered",
            "q": {"seed": 1, "grid": "square", "level": 1},
        }
        y = deepcopy(x)
        y["log"][0]["time"] = 2
        with self.assertRaises(ValueError):
            result.price(x, y, "line", "promise")

    def test_wrong_grid(self):
        with patch.object(check, "floors", return_value={"room": {(0, 0), (1, 0), (1, 1)}}):
            for mode in grid_policy.MODES:
                with self.assertRaises(grid_policy.RangeConflict):
                    check.walk(mode, "room", [[0, 0], [1, 1]])
        valid = {"steps": []}
        bad = {"steps": [[0, "event", None, None, {"action": "Bite", "range": 10}, True]]}
        entry = [
            0,
            "event",
            None,
            None,
            {"action": "inner-entry", "room": "h8", "arrivals": [[19, 11], [19, 12], [20, 11], [20, 12]]},
            False,
        ]
        bad["steps"].insert(0, entry)
        runs = {"square": {1: valid, 2: bad}, "alternating": {1: valid, 2: valid}}
        self.assertEqual(grid_policy.choose(runs, check.spatial)["primary"], "alternating")
        runs["alternating"][1] = bad
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(runs, check.spatial)

    def test_delays_and_return(self):
        pairs = [r for r in result.read(result.PUBLIC / "approach.csv") if r["grid"] == "square"]
        self.assertEqual(len(pairs), 120)
        late = [r for r in pairs if int(r["slow"]) or int(r["falls"])]
        self.assertEqual(len(late), 94)
        self.assertEqual([sum(int(r[k]) for r in late) for k in ("quiet", "warned")], [43, 35])
        trace = [r for r in result.read(result.PUBLIC / "late.csv") if r["grid"] == "square"]
        self.assertEqual([r["detail"] for r in trace if r["event"] == "drink"], ["wizard +5", "rogue +7"])
        self.assertEqual((trace[-1]["event"], trace[-1]["time"]), ("village", "42017"))
        self.assertNotIn("cleric", trace[-1]["detail"])

    def test_open_is_not_permission_to_retry(self):
        for r in self.trials:
            self.assertEqual(
                sum(int(r[k]) for k in ("hostageLost", "noSurvivor", "liveOpen")), int(r["unresolved"])
            )
        d = self.model["summary"]
        self.assertEqual(
            [d["2/square/line"][k] for k in ("liveOpen", "noSurvivor", "savedFromStop", "stoppedInstead")],
            [50, 4, 4, 1],
        )
        self.assertEqual(d["1/square/line"]["liveOpen"], 82)

    def test_preview(self):
        self.assertEqual(crag_view.PAGE.read_bytes(), crag_view.render())
        self.assertNotIn(b"@@DATA@@", crag_view.render())
