"""No optimization against known outcomes; check the sealed approach and stage-specific uncertainties."""

import unittest
from collections import Counter

from strength import shaft_view
from strength.adventure import shaft_check as checks
from strength.adventure import shaft_costs as cost
from strength.adventure import shaft_edition as runtime
from strength.adventure import shaft_results as s


def read(name):
    return s.old.read(s.PUBLIC / name)


class Shaft(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = s.public()
        cls.state = shaft_view.model()
        cls.detail = read("itinerary.csv.gz")

    def test_coverage(self):
        self.assertEqual(self.meta["starts"], 192)
        self.assertEqual(self.meta["total"], 73 * 384)
        self.assertEqual(len(self.detail), 38 * 384)
        self.assertEqual(len(read("mechanism.csv.gz")), 29 * 384)
        self.assertEqual(len(read("h6.csv.gz")), 9 * 384)
        self.assertFalse(self.meta["rankEligible"])
        self.assertEqual(self.meta["primary"], "square")
        self.assertFalse(any(x["quarantined"] for x in self.meta["ranges"].values()))
        self.assertEqual(
            len({(v["side"], v["level"], v["grid"], v["group"], v["seed"]) for v in self.detail}),
            len(self.detail),
        )

    def test_no_double_counting(self):
        for r in self.detail:
            self.assertEqual(
                sum(int(r[k]) for k in ("downAbove", "deadAbove", "aboveWon")), int(r["separated"])
            )
            self.assertLessEqual(int(r["delivered"]), int(r["returned"]))
            if r["group"] == "captives":
                self.assertEqual(int(r["overall"]), int(r["previous"]) + int(r["delivered"]))
            self.assertEqual(int(r["returnedSlot"]) + int(r["returnedAllies"]), int(r["arrivedParty"]))
            if r["side"] == "ref":
                self.assertEqual(sum(int(r[k]) for k in ("firstCast", "shield", "feather", "shieldEarly")), 0)
            if r["lamp"] == "torch":
                self.assertEqual(r["held"], "0")
            if r["mainDash"] == "1":
                self.assertEqual(r["acted"], "0")

    def test_clock(self):
        waits = [
            x
            for x in self.detail
            if x["why"] == "together" and x["group"] == "shelf" and int(x["wait"]) >= 600
        ]
        self.assertTrue(waits)
        for r in self.detail:
            if r["contact"]:
                self.assertEqual(int(r["when"]) + int(r["wait"]) + 6, int(r["contact"]))
                if r["group"] == "press":
                    self.assertEqual(int(r["wait"]), 0)
                if r["matchedTime"] == "1":
                    self.assertGreaterEqual(int(r["wait"]), 60)
                if r["group"] == "quiet":
                    self.assertEqual(r["hearing"], "0")
            if r["prepared"] == "1":
                self.assertEqual(r["group"], "warning")

    def test_no_reaction_forgery(self):
        a = {"id": "wizard", "spell": "Shield", "before": [1], "after": [0], "rank": 1}
        cost.balance(a)
        for patch in ({"after": [1]}, {"id": "rogue"}, {"before": [0], "after": [-1]}):
            with self.assertRaises(ValueError):
                cost.balance({**a, **patch})
        with self.assertRaises(ValueError):
            cost.first_events({"reactions": [[4, {**a, "action": "reaction-cost"}]], "shields": []})

    def test_separate_clocks(self):
        z = self.state["spells"]
        self.assertEqual([z[f"square/{i}/shelf"]["shieldEarly"] for i in (1, 2)], [8, 6])
        self.assertEqual(
            [z[f"square/2/{key}"]["feather"] for key in ("cave", "self", "combined", "shelf")], [0, 8, 8, 7]
        )
        self.assertEqual(z["square/2/shelf"]["deliveredBefore"], z["square/2/shelf"]["deliveredNow"])
        a = next(
            e
            for e in read("reactions.csv")
            if e["group"] == "shelf" and e["level"] == "2" and e["grid"] == "square"
        )
        self.assertEqual([a["gain"], a["loss"]], ["1", "1"])

    def test_armored_resource(self):
        for r in read("front.csv"):
            self.assertEqual(int(r["armorSlots"]) + int(r["cast"]), int(r["baseSlots"]))
            for label in ("base", "armor"):
                shots = r[label + "Hits"].split()
                self.assertEqual(len(shots), int(r[label + "Missile"]))
                for shot in shots:
                    _t, _target, hp, ds, left = shot.split("/")
                    dice = list(map(int, ds.split("-")))
                    self.assertEqual(len(dice), 3)
                    self.assertTrue(all(2 <= n <= 5 for n in dice))
                    self.assertEqual(int(left), max(0, int(hp) - sum(dice)))
        z = next(
            r
            for r in read("armor.csv")
            if r["grid"] == "square" and r["part"] == "all" and r["level"] == "1" and r["group"] == "shelf"
        )
        self.assertEqual(
            [z[k] for k in ("baseMissile", "armorMissile", "baseAnswered", "armorAnswered")],
            ["103", "19", "69", "51"],
        )

    def test_program_sources(self):
        import json

        self.assertEqual(runtime.references(), json.loads((s.HERE / "shaft_sources.json").read_text()))
        self.assertEqual(checks.gap("square", (19, 11), (23, 15)), 20)
        self.assertEqual(checks.gap("alternating", (19, 11), (23, 15)), 30)

    def test_offer(self):
        samples = read("threshold.csv")
        self.assertEqual(len(samples), 36)
        for r in samples:
            self.assertEqual(int(r["n"]), 96)
            self.assertLessEqual(int(r["contact"]), int(r["answered"]))
            self.assertLessEqual(int(r["delivered"]), int(r["overall"]))
            if r["threshold"] == "2" and r["side"] != "armor":
                self.assertEqual(
                    int(r["delivered"]),
                    self.state["stages"][r["grid"] + "/" + r["level"] + "/all/shelf/" + r["side"]][
                        "delivered"
                    ],
                )

    def test_fixed_leader(self):
        order = self.state["order"]["square/2/all/shelf/full"]
        self.assertEqual(
            [
                order[k]
                for k in (
                    "joint",
                    "acted_second",
                    "acted_last",
                    "exposed_second",
                    "exposed_last",
                    "delivered_second",
                    "delivered_last",
                )
            ],
            [71, 71, 37, 68, 52, 35, 45],
        )

    def test_pairs(self):
        for row in self.state["pair"].values():
            self.assertEqual(row["deliveredNet"], row["gain"] - row["loss"])
        self.assertEqual(
            [self.state["pair"]["square/2/" + p + "/grip"]["deliveredNet"] for p in ("a", "b", "all")],
            [1, -3, -2],
        )
        self.assertEqual(self.state["pair"]["square/2/all/shelf"]["deliveredNet"], 7)

    def test_boundaries(self):
        samples = [r for r in read("comparison.csv") if r["part"] == "all"]
        self.assertEqual(len(samples), 52)
        counts = Counter(x["label"] for x in samples)
        self.assertEqual(counts["opposite-down"], 4)
        self.assertEqual({r["includingOpen"] for r in samples}, {"open"})
        self.assertEqual(read("ledger.csv")[:-2], s.old.read(s.LEDGER))

    def test_page(self):
        self.assertEqual(shaft_view.render(), shaft_view.PAGE.read_bytes())
        self.assertNotIn(b"@@DATA@@", shaft_view.render())

    def test_landing_controls(self):
        from strength.adventure import lip_results

        self.assertEqual(lip_results.public()["runs"], 6144)
        self.assertEqual(len(read("positions.csv.gz")), 7680)
        info = self.state["landing"]
        self.assertEqual(
            [info[f"square/2/all/full/{k}"]["last"] for k in ("original", "10", "12", "blind", "aware")],
            [45, 38, 36, 39, 43],
        )
        self.assertEqual(
            [info[f"square/2/all/full/{k}"]["second"] for k in ("original", "10", "12", "blind", "aware")],
            [35, 36, 33, 39, 35],
        )
        for row in read("landing.csv"):
            self.assertEqual(
                int(row["joint"]), sum(int(row[k]) for k in ("equal", "different", "incomplete"))
            )
            for label in ("second_", "last_"):
                self.assertEqual(
                    int(row[label + "other"]),
                    sum(int(row[label + k]) for k in ("cleric", "warlock", "rogue")),
                )
                self.assertEqual(
                    int(row[label + "dead"]),
                    sum(int(row[label + k]) for k in ("dcleric", "dwarlock", "drogue", "seatDead")),
                )
        self.assertEqual(read("history.csv")[:-2], read("ledger.csv"))
