import unittest
from collections import Counter
from fractions import Fraction as F

from strength import daystart_view
from strength.adventure import daystart_audit as checks
from strength.adventure import daystart_care as care
from strength.adventure import daystart_report as report
from strength.adventure import daystart_scope
from strength.adventure.grid_policy import RangeConflict, choose
from strength.adventure.sortie_results import rows


class DayStart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.note = report.public()
        cls.data = daystart_view.model()["data"]
        cls.raw = rows(report.PUBLIC / "openings.csv.gz")

    def group(self, condition, who="Cleric"):
        return self.data[f"{condition}/square/all/{who}"]

    def test_frozen_inputs_and_results(self):
        pins = report.verify()
        self.assertFalse(self.note["rankEligible"])
        self.assertEqual(pins["runs"], self.note["files"])
        self.assertEqual(pins["cave"], self.note["cave"])
        self.assertEqual(self.note["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(len(self.raw), 17 * 2 * 2 * 128)
        self.assertEqual(
            len({tuple(x[k] for k in ("case", "grid", "seed", "team")) for x in self.raw}), len(self.raw)
        )

    def test_spent_before_inner_door(self):
        for who in ("Cleric", "Ref"):
            for case, n in (
                ("before", 3),
                ("march", 1),
                ("early", 1),
                ("rope", 2),
                ("rest", 3),
                ("quiet", 2),
                ("calm", 3),
            ):
                group = self.group(case, who)
                self.assertEqual(group["pactRoom"], n * group["entered"])
            a, b = self.group("march", who), self.group("notes", who)
            self.assertEqual((a["contact"], b["contact"]), (128, 0))
            self.assertEqual(a["at8"] - b["at8"], 60 * 128)
            self.assertEqual(b["pillar"], a["pillar"])
        self.assertEqual([self.group(c)["pillar"] for c in ("march", "rope", "rest")], [104, 114, 118])
        self.assertEqual([self.group(c, "Ref")["pillar"] for c in ("march", "rope", "rest")], [69, 74, 74])

    def test_depleted_wish_is_not_a_failure_or_a_refill(self):
        for c in ("prayer", "divine"):
            g = self.group(c, "Ref")
            self.assertEqual((g["noCopy"], g["entered"], g["pillarOpen"]), (46, 75, 53))
            for v in self.raw:
                if v["case"] != c:
                    continue
                self.assertEqual((v["deputy8"], v["wish8"]), ("0", "1" if v["team"] == "Cleric" else "0"))
                if v["why"] == "no-copy":
                    self.assertEqual((v["result"], v["low2"], v["high2"]), ("???", "0", "200"))
        self.assertEqual(self.group("prayer")["dice"], 1174)
        self.assertEqual(self.group("rest")["dice"], 1352)
        self.assertEqual(self.group("prayer-quiet", "Ref")["noCopy"], 0)

    def test_unverified_start_is_not_a_zero(self):
        for who in ("Cleric", "Ref"):
            for c in ("missing", "blocked"):
                x = self.group(c, who)
                self.assertEqual((x["low2"], x["high2"], x["entered"], x["pending"]), (0, 25600, 0, 128))
            x = self.group("camp", who)
            self.assertEqual(x["rejected"] + x["stage"], 128)
            self.assertEqual(x["stage"], 26 if who == "Cleric" else 15)
            self.assertEqual(self.group("missing", who)["flights"], 0)
            self.assertEqual(self.group("blocked", who)["flights"], 256)
        for v in rows(report.PUBLIC / "rest.csv"):
            d, p = checks.rest(int(v["seed"]), v["team"])
            self.assertEqual([int(v[i]) for i in checks.IDS], d)
            self.assertEqual(all(p), bool(int(v["whole"])))

    def test_earlier_spell_versus_exit(self):
        diff = [
            x
            for x in rows(report.PUBLIC / "decisions.csv.gz")
            if x["grid"] == "square"
            and x["team"] == "Cleric"
            and x["base"] == "quiet"
            and x["test"] == "calm"
            and x["previous"][1] == "Y"
            and x["now"][1] != "Y"
        ]
        self.assertEqual(len(diff), 4)
        for x in diff:
            self.assertEqual((x["previous"], x["now"]), ("-Y-", "Y?Y"))
            self.assertIn("withdraw-disengage", x["earlier"])
            self.assertIn("dispel-pillar", x["later"])

    def test_difference_directions(self):
        diff = rows(report.PUBLIC / "changes.csv")
        self.assertEqual(len(diff), len(report.LINKS) * 2 * len(report.METRICS))
        self.assertTrue(all(x["label"] == "open" for x in diff if x["metric"] == "score"))
        self.assertEqual(sum(x["label"].startswith("opposite") for x in diff), self.note["opposite"])
        self.assertEqual(sum(int(x["both"]) for x in diff if x["label"].startswith("opposite")), 12)

    def test_first_aid_does_not_wake_a_patient(self):
        a = rows(report.PUBLIC / "aid.csv")
        for n in (1, 3):
            sample = [x for x in a if x["helpers"] == str(n) and x["grid"] == "square"]
            self.assertEqual(len(sample), 46 * 2)
            for x in sample:
                values = care.exact(int(x["bad"]), int(x["good"]), n)
                self.assertEqual(
                    tuple(F(x[k]) for k in ("stableChance", "awakeChance", "deathChance")), values
                )
                self.assertEqual(sum(values), 1)
                if x["result"] == "stable":
                    self.assertGreater(int(x["earliestWake"]), int(x["protected"]))
        self.assertEqual(care.exact(3, 0, 1), (0, 0, 1))
        self.assertEqual(care.exact(2, 3, 3), (1, 0, 0))

    def test_seagrow_carryover(self):
        a = rows(report.PUBLIC / "cave.csv")
        self.assertEqual(len(a), 64)
        camps = [x for x in a if x["rests"] == "4"]
        self.assertEqual(len(camps), 5)
        for x in camps:
            self.assertEqual(x["gift"], x["waitGift"])
            self.assertEqual(x["delivered"], x["waitDelivered"])
            self.assertGreater(int(x["hp"]), int(x["waitHp"]))

    def test_full_coverage_is_not_implied(self):
        data = daystart_scope.inventory()
        self.assertEqual(Counter(v["evidence"] for v in data), {"conditional": 1, "handoff": 1, "review": 51})
        self.assertEqual([v["level"] for v in data if v["key"] == "4D"], [17, 18, 19, 20])

    def test_fallback_applies_to_the_complete_batch(self):
        def row(ft):
            return (None, {"steps": [[6, "upper", {"pace": 60, "moves": 1, "feet": ft, "seconds": 6}]]})

        tables = {"square": {1: row(40), 2: row(35)}, "alternating": {1: row(40), 2: row(40)}}
        self.assertEqual(choose(tables, checks.geometry)["primary"], "alternating")
        tables["alternating"][1] = row(35)
        self.assertRaises(RangeConflict, choose, tables, checks.geometry)

    def test_generated_page(self):
        self.assertEqual(len(self.data), 204)
        self.assertEqual(daystart_view.PAGE.read_bytes(), daystart_view.render())
