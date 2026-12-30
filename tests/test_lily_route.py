"""Cross-check observations. No unreplayed route counts as a failed outcome."""

import unittest
from collections import Counter, defaultdict

from strength.adventure import lily_route as route
from strength.adventure import lily_tower as trial
from strength.adventure.captive_report import data


class RoomContact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = data(route.PUBLIC / "approach.csv.gz")
        cls.by = {(int(v["wave"]), v["identity"], v["arm"]): v for v in cls.rows}

    def test_source(self):
        stamp = route.audit()
        self.assertEqual(stamp["version"], trial.BASE_COMBAT)
        self.assertRaises(ValueError, trial.change, b"unverified")
        self.assertEqual(
            {k: v["modifier"] for k, v in trial.tools().items()},
            {"Rogue": 7, "Artificer": 5},
        )

    def test_population(self):
        self.assertEqual(len(self.rows), len(trial.FIVE) * 3 * len(route.ARMS))
        self.assertEqual(len(self.by), len(self.rows))
        for (b, k, arm), v in self.by.items():
            self.assertEqual(v["rankEligible"], "False")
            n = int(v["n"])
            self.assertEqual(n, 286 if b else 572)
            for f, scale in (
                ("all", 1),
                ("withdrawAll", 1),
                ("lost", 12),
                ("equal", 12),
                ("withdrawLost", 12),
                ("withdrawEqual", 12),
            ):
                x = int(v[f])
                self.assertAlmostEqual(
                    float(v[f + "Net"]),
                    (x - int(self.by[b, "Ref", arm][f])) / (n * scale),
                )
                if not b:
                    self.assertEqual(x, sum(int(self.by[p, k, arm][f]) for p in (1, 2)))
            self.assertEqual(int(v["unsettled"]) + int(v["started"]), n)
            self.assertGreaterEqual(int(v["local"]), int(v["won"]))
            self.assertEqual(int(v["local"]), int(v["entered"]))
            self.assertLessEqual(int(v["started"]), int(v["won"]))
            self.assertEqual(
                int(v["withdrawAll"]), int(v["conditionalAll"]) + int(v["all"])
            )
            self.assertEqual(int(v["equal"]), int(v["recovered"]) * 3)
            self.assertEqual(int(v["lost"]), int(v["first"]) * 8 + int(v["recovered"]))
            self.assertLessEqual(int(v["blindEqual"]), 9 * int(v["started"]))
            self.assertEqual(
                int(v["all"]) + int(v["stockGain"]),
                int(v["fullStock"]) + int(v["stockLoss"]),
            )
            self.assertEqual(v["door"], self.by[b, k, "paired"]["door"])
            if arm == "stored":
                self.assertEqual(int(v["usingTools"]), 0)

    def test_tool_access_and_survivors(self):
        for b in (1, 2):
            for k in ("Artificer", "Rogue"):
                self.assertGreater(int(self.by[b, k, "paired"]["usingTools"]), 0)
                self.assertGreater(
                    int(self.by[b, k, "paired"]["entered"]),
                    int(self.by[b, k, "stored"]["entered"]),
                )
        corpse = self.by[0, "Ref", "paired"]
        self.assertGreater(int(corpse["withLoss"]), 0)
        self.assertGreater(int(self.by[0, "Ref", "grab"]["held"]), 0)

    def test_unresolved_outside_phase(self):
        sample = {
            k: 0
            for k in (
                "entered",
                "door",
                "ilmar",
                "tries",
                "departed",
                "window",
                "attempted",
                "held",
                "reacted",
                "escapeHP",
                "started",
                "won",
                "local",
                "withLoss",
                "dead",
                "all",
                "first",
                "afterAll",
                "conditionalAll",
                "withdrawAll",
                "lost",
                "recovered",
                "equal",
                "afterLost",
                "afterEqual",
                "stockGain",
                "fullStock",
                "stockLoss",
            )
        }
        route.check(sample, 1)
        for k in (
            "all",
            "attempted",
            "departed",
            "held",
            "withLoss",
            "lost",
            "entered",
            "door",
        ):
            self.assertRaises(ValueError, route.check, sample | {k: 1}, 1)

    def test_separate_confirmation(self):
        rows = data(route.PUBLIC / "confirmation.csv")
        by = {(v["identity"], v["part"], int(v["wave"])): v for v in rows}
        self.assertEqual(len(rows), 3 * len(route.CONFIRM) * len(route.TERMS))
        self.assertEqual(len(rows), len(by))
        for (name, field, batch), v in by.items():
            self.assertEqual(v["rankEligible"], "False")
            self.assertEqual(int(v["n"]), 286 * route.REPEATS * (1 + int(not batch)))
            self.assertEqual(v["reference"], by["Ref", field, batch]["value"])
            self.assertAlmostEqual(
                float(v["delta"]),
                (int(v["value"]) - int(v["reference"]))
                / (int(v["n"]) * int(v["units"])),
            )
            if name == "Ref":
                self.assertEqual(float(v["samplingSE"]), 0)
            if not batch:
                self.assertEqual(
                    int(v["value"]),
                    sum(int(by[name, field, i]["value"]) for i in (1, 2)),
                )

    def test_repeated_only_from_fixed_contact(self):
        groups = defaultdict(list)
        for v in data(route.PUBLIC / "follow.csv"):
            groups[v["origin"]].append(v)
            self.assertEqual(v["rankEligible"], "False")
            self.assertEqual(int(v["n"]), 512)
            self.assertEqual(int(v["kept"]), int(v["both"]) + int(v["worse"]))
            self.assertEqual(int(v["renewed"]), int(v["both"]) + int(v["better"]))
        n = Counter(v[0]["mode"] for v in groups.values())
        for group in groups.values():
            self.assertEqual(sorted(int(q["batch"]) for q in group), [1, 2])
            self.assertEqual(group[0]["original"], group[1]["original"])
        main = [v for (b, k, m), v in self.by.items() if b == 0 and m == "paired"]
        self.assertEqual(n["lost"], sum(int(v["stockLoss"]) for v in main))
        self.assertEqual(n["gained"], sum(int(v["stockGain"]) for v in main))
