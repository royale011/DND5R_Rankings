from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import foundry_parley as voice
from strength.adventure.captive_report import data


def person(hear=False, ready="", fighter=False):
    marks = ((2, 2, 2), (False, False, False), fighter, False, False, False)
    return marks, hear, ready, fighter


class Parley(TestCase):
    def test_before_and_after_an_attack(self):
        team = (person(True, "pact"), person(), person(), person())
        for k, expected in (
            ("pocket", F(9, 20)),
            ("show", F(279, 400)),
            ("defensive", F(279, 400) ** 2),
            ("employer", F(9, 20) ** 2),
            ("noToken", F(9, 20) ** 4),
        ):
            row = dict(
                zip(voice.NAMES, voice.encounter(team, voice.CASES[k]), strict=True)
            )
            self.assertEqual(row["talk"], expected)
            self.assertEqual(row["pact"], expected)
        self.assertRaises(ValueError, voice.Case, "papers", True)
        self.assertRaises(ValueError, voice.use, (0, 0, 0, 0), 1)

    def test_spending_and_nondisclosure(self):
        team = (person(False, "pact"), person(True), person(fighter=True), person())

        def result(name):
            return dict(
                zip(voice.NAMES, voice.encounter(team, voice.CASES[name]), strict=True)
            )

        a = result("supported")
        b = result("noVisit")
        self.assertEqual(a["cast"], b["cast"])
        self.assertEqual(b["linked"], 0)
        self.assertLess(result("last")["cast"], a["cast"])
        self.assertEqual(result("insideOnly")["cast"], result("insideOnly")["linked"])
        for missing in (0, 1):
            plain = list(team)
            plain[missing] = person()
            self.assertEqual(
                voice.encounter(tuple(plain), voice.CASES["supported"])[5], 0
            )

    def test_same_companions(self):
        voice.build()
        rows = data(voice.PUBLIC / "offers.csv.gz")
        results = {(t["identity"], t["variant"], t["case"]): t for t in rows}
        self.assertEqual(len(results), len(rows))
        for (k, v, name), t in results.items():
            self.assertEqual(F(t["linked"]) + F(t["missing"]), F(t["cast"]))
            self.assertLessEqual(F(t["cast"]), F(t["talk"]))
            self.assertLessEqual(F(t["pact"]), F(t["cast"]))
            self.assertEqual(t["rankEligible"], "False")
            if name == "supported":
                for q in ("noVisit", "locator", "insideOnly"):
                    self.assertEqual(t["cast"], results[k, v, q]["cast"])
                self.assertEqual(results[k, v, "noVisit"]["linked"], "0")
                self.assertLessEqual(F(results[k, v, "last"]["cast"]), F(t["cast"]))
        groups = data(voice.PUBLIC / "history.csv")
        self.assertEqual(len(groups), len({x["scope"] for x in groups}))
        self.assertEqual(
            sum(
                int(x["opposite-up"])
                for x in groups
                if x["scope"] == "4/metalworks/cast/pocket/show"
            ),
            436,
        )
