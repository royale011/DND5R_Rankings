from dataclasses import replace
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import nightsea_terms as study
from strength.adventure.captive_report import data


class Oaths(TestCase):
    def test_announcement(self):
        options = {
            "promised": "Atiba-Pa",
            "available": frozenset(study.CITY),
            "can_copy": None,
            "can_wait": True,
            "independent": False,
        }
        self.assertEqual(study.choose(**options), "ask-copy")
        options["can_copy"] = True
        self.assertEqual(study.choose(**options), "agree-copy")
        options["can_copy"] = False
        self.assertEqual(study.choose(**options), "seek-alternative")
        self.assertEqual(study.choose(**options, pretext=True), "comparison")
        options.update(independent=True)
        self.assertEqual(study.choose(**options, pretext=True), "own-route")
        options.update(independent=False, promised="Broumane")
        self.assertEqual(study.choose(**options), "honor")
        options.update(available=frozenset(["Broumane"]), can_copy=True)
        self.assertRaises(ValueError, study.choose, **options)

    def test_word_does_not_decide_delivery(self):
        volumes = study.ends.TOMES
        journey = study.ends.Return(volumes, 40, 60, 70, "Atiba-Pa", volumes)
        deal = study.Offer("Broumane", "original", 1, 2, 12)
        first = study.Passage(
            0, 20, 25, journey, deal, word=study.Word(2, "pretext"), evaded=38
        )
        later = replace(first, word=study.Word(2, "sincere", 27, 30, "later request"))
        self.assertEqual(first.observe(0, "Djeneba"), later.observe(0, "Djeneba"))
        self.assertEqual(later.observe(28, "Atiba-Pa")["intention"], "intended")
        self.assertEqual(later.observe(30, "Atiba-Pa")["intention"], "reconsidered")
        self.assertEqual(first.observe(30, "Atiba-Pa")["intention"], "comparison")
        self.assertFalse(first.observe(37, "Atiba-Pa")["deceived"])
        self.assertRaises(
            ValueError,
            replace,
            later,
            word=study.Word(2, "sincere", 27, 39, "wrong order"),
        )
        self.assertRaises(ValueError, study.Word, 2, "sincere", 1, 4, "known")
        self.assertRaises(ValueError, study.Word, 2, "sincere", 3, 4, "")
        for route in (first, later, replace(first, word=None)):
            self.assertIsNone(route.observe(69, "Atiba-Pa")["originals"])
            result = route.observe(70, "Atiba-Pa", closed=True)
            self.assertTrue(result["originals"])
            self.assertFalse(result["counterpart"])
            self.assertFalse(route.observe(70, "Broumane", closed=True)["originals"])

    def test_compatible_offer(self):
        volumes = study.ends.TOMES
        end = 110 + study.WEEK
        leg = study.ends.Return(
            volumes, end, end + 4000, end + 8000, "Djeneba", volumes
        )
        oath = study.Offer("Zisatta", "copy", 1, 2, 14, 2)
        t = study.Passage(0, 60, 89, leg, oath, copy=study.Copy(110, end, volumes))
        self.assertFalse(t.observe(end - 1, "Djeneba")["copy"])
        self.assertTrue(t.observe(end, "Djeneba")["counterpart"])
        self.assertIsNone(t.observe(end, "Djeneba")["originals"])
        self.assertTrue(t.observe(end + 8000, "Djeneba", closed=True)["originals"])
        self.assertFalse(
            replace(t, copy=replace(t.copy, finished=end - 1)).observe(
                end + 8000, "Djeneba"
            )["counterpart"]
        )
        self.assertRaises(
            ValueError, replace, t, copy=replace(t.copy, finished=end + 1)
        )
        self.assertRaises(ValueError, replace, oath, agreed_copy=3)
        self.assertRaises(ValueError, replace, oath, who="Broumane")
        self.assertRaises(ValueError, replace, t, copy=None, deal=None, independent=3)
        other = replace(
            t, copy=None, deal=None, independent=3, proof="verified bearing"
        )
        self.assertTrue(other.observe(end + 8000, "Djeneba", closed=True)["originals"])

    def test_assignment(self):
        study.build()
        teams = data(study.PUBLIC / "trios.csv")
        self.assertEqual(sum(F(x["Refmean"]) > F(x["Reftypical"]) for x in teams), 15)
        row = next(t for t in teams if t["trio"] == "Artificer/Barbarian/Rogue")
        self.assertEqual((F(row["Refmean"]), F(row["Reftypical"])), (1, F(279, 400)))
        changes = data(study.PUBLIC / "changes.csv.gz")
        table = data(study.PUBLIC / "signs.csv")
        self.assertEqual(
            table, [{k: str(v) for k, v in x.items()} for x in study.flips(changes)]
        )
        q = next(t for t in table if t["case"] == "12/sea/copytypical")
        self.assertEqual(q["reserve"], q["flip"])
        self.assertEqual(q["flip"], "262")
