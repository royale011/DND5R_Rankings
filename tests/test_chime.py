import unittest
from collections import Counter

from strength import chime_view
from strength.adventure import chime_audit as audit
from strength.adventure import chime_report as report
from strength.adventure.sortie_results import rows


class Chamber(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.note = report.public()
        cls.model = chime_view.model()
        cls.scene = rows(report.PUBLIC / "outcomes.csv.gz")
        cls.rings = rows(report.PUBLIC / "carriers.csv.gz")

    def test_all_sources_and_arms(self):
        pins = report.sources()
        self.assertFalse(self.note["rankEligible"])
        self.assertEqual(len(pins["sources"]), 35)
        self.assertEqual(len(pins["raw"]), 84)
        self.assertEqual((len(self.scene), len(self.rings)), (18336, 3072))
        self.assertTrue(all(s == {"primary": "square", "quarantined": {}} for s in self.note["grid"]))

    def test_pay_comes_before_resistance(self):
        group = [x for x in self.scene if x["test"] == "base"]
        yes = [x for x in group if x["rule"] == "strict"]
        self.assertEqual(len(yes), 768)
        self.assertEqual(sum(int(x["entered"]) for x in yes), 420)
        self.assertEqual(sum(int(x["weak"]) for x in yes), 246)
        self.assertEqual(sum(int(x["won"]) for x in yes), 0)
        self.assertEqual(sum(int(x["won"]) for x in group), 246)
        for x in self.scene:
            if x["resisted"] == "1":
                self.assertEqual((x["uses"], x["weak"], x["won"]), ("0", "1", "0"))
                self.assertGreater(int(x["prior"]), 0)
            if x["rule"] == "strict" and x["won"] == "1":
                self.assertEqual(x["prior"], "0")

    def test_following_turn_is_separate(self):
        a = rows(report.PUBLIC / "activation.csv.gz")
        self.assertEqual(self.note["comparison"], {"actorChanged": 599, "changed": 1288, "matched": 8160})
        self.assertEqual(len(a), 1288)
        self.assertEqual(sum(int(x["later"]) for x in a), 599)
        self.assertEqual(len({(r["test"], r["plan"], r["n"]) for r in a}), len(a))

    def test_no_independent_samples_from_permutations(self):
        first = {x["seed"] for x in self.scene if x["test"] == "pressure"}
        main = {x["seed"] for x in self.scene if x["test"] == "confirm"}
        self.assertFalse(first & main)
        self.assertEqual((len(first), len(main)), (32, 144))
        a = [
            x
            for x in self.scene
            if x["test"] == "pressure" and x["rule"] == "strict" and x["plan"] == "change" and x["won"] == "1"
        ]
        self.assertEqual(Counter(x["seed"] for x in a), {"83321003": 6})

    def test_pressure_and_precautions(self):
        def case(k, m="dagger"):
            return self.model["cave"][k + "/strict/blind/" + m + "/all"]

        self.assertEqual(
            [case("confirm/" + x)["won"] for x in ("plain", "change", "last", "light")], [0, 9, 4, 20]
        )
        self.assertEqual(case("confirm/change")["empty"], 16)
        self.assertEqual(case("knock/prompt")["won"], 0)
        self.assertEqual(case("knock/guarded")["won"], 71)
        self.assertEqual(case("knock/guarded", "rotten-fate")["won"], 55)
        self.assertEqual(
            [case("supply/" + x)["won"] for x in ("one", "none", "share", "spent")], [0, 0, 71, 0]
        )
        self.assertEqual(case("knock/refusal")["slain"], 71)
        for m in ("dagger", "rotten-fate"):
            f = case("form/four", m)
            s = case("form/shape", m)
            self.assertEqual(f["won"], s["won"])
            self.assertEqual(s["form"], s["won"])
            self.assertFalse(f["form"])

    def test_dropped_or_consumed_item_not_available(self):
        for r in self.rings:
            self.assertEqual(int(r["exiled"]) + int(r["heard"]), int(r["known"]))
            if r["used"] == "1":
                self.assertEqual(r["exiled"], "1" if int(r["prior"]) == 0 else "0")
            if r["policy"] == "signal":
                self.assertEqual(r["known"], r["other"])
                self.assertEqual(r["exiled"], "0")
        actual = self.model["tower"]["direct/break/current/Rogue/all"]
        self.assertEqual([actual[k] for k in ("n", "used", "known", "other", "extra")], [64, 21, 46, 33, 13])
        spare = self.model["tower"]["capture/break/current/Rogue/all"]
        self.assertEqual(spare["extra"], 0)

    def test_inconsistent_proof_cannot_be_accepted(self):
        a = {
            "q": {},
            "at": 10,
            "prior": "abc",
            "pay": [[1]],
            "won": False,
            "occupants": [],
            "ch": {"automaticFailure": True, "spend": True},
        }
        b = dict(a, won=True, ch={"automaticFailure": True, "spend": False})
        self.assertRaises(ValueError, audit.partner, a, b, None)
        self.assertRaises(ValueError, audit.partner, a, dict(b, pay=[]), None)
        self.assertRaises(ValueError, audit.addressed, 1, [[[1, "save", 1], [[20, 21]]]], "ritual-turn")

    def test_rendered(self):
        self.assertEqual(len(self.model["cave"]), 222)
        self.assertTrue(
            all(
                {"ray", "bard", "form", "limit", "entered"} <= row.keys()
                for row in self.model["cave"].values()
            )
        )
        self.assertEqual(chime_view.render(), chime_view.PAGE.read_bytes())
        self.assertNotIn(b"@@DATA@@", chime_view.render())
