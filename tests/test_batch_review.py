"""Verify both views without taking an already rendered grade as the oracle."""

from collections import Counter
import math
import unittest

from strength.batch_review import BOTH, FIXED, RELATIVE, STABLE, counts, evaluate, references, section
from strength.bands import EX, CUTS, ORDER, band, label
from strength.formal_measures import minimum_folder
from strength.percentiles import approved
from strength.repeatability import pairs, reviews
from strength.storage import ROOT
from tools.ranking_scale import parse_overall_review, parse_overall_review_text


class BatchPositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = minimum_folder()
        cls.raw = pairs(cls.folder)
        cls.checked = reviews(cls.folder)
        cls.members = {r["identity"]: r["class"] for r in approved()[0]["official_subclasses"]}

    def test_independent_weighted_midrank_for_every_published_pair(self):
        m = Counter(self.members.values())
        self.assertEqual((len(self.members), len(m)), (143, 13))
        # A separate calculation sums lower and tied masses directly using equal class weights.
        denominator = math.lcm(*m.values())
        weights = {k: denominator // m[c] for k, c in self.members.items()}
        population = {
            (t, j): [(self.raw[k, t][j], weights[k]) for k in self.members]
            for t in range(1, 5)
            for j in (0, 1)
        }
        self.assertEqual(self.checked.keys(), self.raw.keys())
        for (k, t), result in self.checked.items():
            self.assertEqual(result.scores, self.raw[k, t])
            for j, x in enumerate(result.scores):
                p = 50 * sum(w * ((x > y) + (x >= y)) for y, w in population[t, j]) / (denominator * len(m))
                expected = "EX" if x >= EX[t - 1] else ORDER[sum(p >= edge for edge in CUTS)]
                self.assertEqual(result.positions[j], p, (k, t, j))
                self.assertEqual(result.relative[j], expected)
                self.assertEqual(result.fixed[j], band(t, x))

    def test_subclass_totals_and_opposite_directions(self):
        from strength.scoring import Scores

        if self.folder.name != "v2.41.4-strength-602518e4ec911ddb":
            self.skipTest("Frozen decision snapshot")
        bank = Scores(self.folder)
        group = [
            v
            for (k, t), v in self.checked.items()
            if k in bank.by_key and bank.by_key[k].shelf == "same" and bank.by_key[k].kind == "subclass"
        ]
        self.assertEqual(counts(group), {STABLE: 1808, FIXED: 154, RELATIVE: 19, BOTH: 85})
        mount = self.checked["Fighter/Cavalier/XGE", 1]
        self.assertEqual((mount.fixed, mount.relative, mount.category), (("A+", "S-"), ("S-", "A+"), BOTH))
        self.assertEqual(self.checked["Artificer/Battle Smith/EFA", 1].category, FIXED)
        self.assertEqual(self.checked["Ranger/Winter Walker/FRHoF", 1].category, RELATIVE)
        self.assertEqual(self.checked["Wizard/Chronurgy Magic/EGW", 1].category, STABLE)
        self.assertEqual(counts(self.checked.values()), {STABLE: 2093, FIXED: 163, RELATIVE: 20, BOTH: 96})

    def test_only_reference_members_affect_the_distribution(self):
        original = references(self.raw)
        changed = dict(self.raw)
        changed["extra", 1] = (0, 70)
        self.assertEqual(original, references(changed))
        k = next(iter(self.members))
        del changed[k, 1]
        with self.assertRaises(ValueError):
            references(changed)
        changed[k, 1] = (0, float("nan"))
        with self.assertRaises(ValueError):
            references(changed)

    def test_ex_uses_absolute_score_on_both_sides(self):
        refs = references(self.raw)
        for t, cut in enumerate(EX, 1):
            pair = (math.nextafter(cut, 0), cut)
            review = evaluate(t, pair, refs)
            self.assertEqual(review.category, BOTH)
            self.assertEqual(review.fixed, ("S+", "EX"))
            self.assertEqual(review.relative, ("S+", "EX"))
            self.assertEqual(label(t, cut, review), "EX（双重临界）")
            self.assertEqual(label(t, cut), "EX")
            with self.assertRaises(ValueError):
                label(t % 4 + 1, cut, review)
            with self.assertRaises(ValueError):
                label(t, cut - 1, review)

    def test_current_grades_and_earlier_v3_notes_are_readable(self):
        path = ROOT / "Rankings/战士/骑兵.md"
        original = path.read_text("utf8")
        review = parse_overall_review(path)
        self.assertEqual(review.rows[0].band_label, "S-（双重临界）")
        self.assertIn(section({t: self.checked["Fighter/Cavalier/XGE", t] for t in range(1, 5)}), original)
        history = original.replace("S-（双重临界）", "S-（临界 A+）")
        self.assertEqual(parse_overall_review_text(history).rows[0].rank, "S-")
        with self.assertRaises(ValueError):
            parse_overall_review_text(original.replace("S-（双重临界）", "S-（伪临界）"))
