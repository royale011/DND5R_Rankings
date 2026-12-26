import unittest

from strength.adventure import ability_measurement as power
from strength.adventure import remaining_report as end
from strength.adventure.captive_report import data


class Continuation(unittest.TestCase):
    def test_repeat_is_not_a_new_opening(self):
        self.assertEqual(power.verify(), 704)
        estimates = data(power.PUBLIC / "estimates.csv")
        self.assertTrue(all(row["rankEligible"] == "False" for row in estimates))
        all_pairs = [row for row in estimates if row["batch"] == "all"]
        eighth = [row for row in all_pairs if row["repeat"] == "8"]
        self.assertEqual(len(eighth), 22)
        self.assertEqual({row["n"] for row in eighth}, {"572"})
        self.assertEqual({row["reversed"] for row in eighth}, {"0"})
        self.assertTrue(any(int(row["opposedSurvival"]) for row in eighth))
        raw = {
            row["repeat"]: int(row["change12"])
            for row in all_pairs
            if row["grid"] == "square" and "/Mastermind/" in row["identity"]
        }
        self.assertEqual((raw["1"], raw["8"]), (-2, 47))
        death = next(
            row
            for row in eighth
            if row["grid"] == "square" and "Long Death" in row["identity"]
        )
        self.assertEqual(
            (death["ordinary"], death["enabled"], death["change12"]),
            ("46", "93", "3023"),
        )

    def test_revised_details_keep_the_same_mission(self):
        self.assertEqual(end.verify(), 199)
        updates = data(end.PUBLIC / "updated.csv")
        self.assertEqual(len(updates), 117)
        self.assertEqual(sum(v["oldNor"] != v["currentNor"] for v in updates), 5)
        prior = ["old", "offsite", {"wait": {"met": 1}}]
        new = ["new", "offsite", {"wait": {"met": 0}}]
        with self.assertRaises(ValueError):
            end.read_full({"same": True, "checks": 1}, new, prior)

    def test_original_party_is_not_every_possible_helper(self):
        self.assertIs(
            end.verdict("station", return_possible=True), end.rule.Verdict.UNKNOWN
        )
        self.assertIs(
            end.verdict("station", return_possible=False), end.rule.Verdict.ENDED
        )
        rows = data(end.PUBLIC / "stops.csv")
        self.assertTrue(all(row["rankEligible"] == "False" for row in rows))

        def total(field, grid="square"):
            return sum(int(t[field]) for t in rows if t["grid"] == grid)

        self.assertEqual(
            [total(k) for k in ("exhausted", "four", "split", "limited", "retreat")],
            [4085, 3174, 911, 8780, 8429],
        )
        self.assertEqual(total("afterWindow", "alternating"), 1)
        self.assertEqual(total("upper12") - total("limited12"), total("exhausted") * 9)
