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
                if x >= max(y for y, _ in population[t, j]):
                    p = 100.0
                expected = "EX" if x >= EX[t - 1] else ORDER[int(p>0)+sum(p >= edge for edge in CUTS[t-1])]
                self.assertEqual(result.positions[j], p, (k, t, j))
                self.assertEqual(result.relative[j], expected)
                self.assertEqual(result.fixed[j], band(t, x))

    def test_subclass_totals_and_opposite_directions(self):
        from strength.scoring import Scores

        if self.folder.name not in ("v2.41.4-strength-602518e4ec911ddb", "v2.41.4-strength-1d3c266b34a63cca"):
            self.skipTest("Frozen decision snapshot")
        bank = Scores(self.folder)
        group = [
            v
            for (k, t), v in self.checked.items()
            if k in bank.by_key and bank.by_key[k].shelf == "same" and bank.by_key[k].kind == "subclass"
        ]
        self.assertEqual(counts(group), {STABLE: 1838, FIXED: 127, RELATIVE: 36, BOTH: 65})
        mount = self.checked["Artificer", 2]
        self.assertEqual((mount.fixed, mount.relative, mount.category), (("S", "A+"), ("A+", "S"), BOTH))
        self.assertEqual(self.checked["Artificer/Battle Smith/EFA", 1].category, FIXED)
        self.assertEqual(self.checked["Barbarian/Path of Wild Magic/TCE", 1].category, STABLE)
        self.assertEqual(self.checked["Barbarian/Path of the Spell Scorned/CthulhuTorchlight", 1].category, RELATIVE)
        self.assertEqual(self.checked["Wizard/Chronurgy Magic/EGW", 1].category, STABLE)
        # The immutable paired file still contains 16 careers. Check all
        # four original categories first, then the exact admission projection.
        from strength.batch_review import assess
        from strength.build_scope import catalog
        from strength.repeatability import estimate
        original={(r.subject.key,r.tier):tuple(pair) for r,pair,_ in estimate(self.folder,archive=True)}
        self.assertEqual(references(original),references(self.raw))
        audited=assess(original,references(original))
        self.assertEqual(counts(audited.values()), {STABLE: 2116, FIXED: 138, RELATIVE: 39, BOTH: 79})
        removed={(r.key,t) for r in catalog().values() if r.missing for t in range(1,5)}
        self.assertEqual(len(removed),24)
        self.assertEqual(audited.keys()-self.checked.keys(),removed)
        self.assertEqual(self.checked,{k:v for k,v in audited.items()if k not in removed})
        self.assertEqual(counts(self.checked.values()), {STABLE: 2096, FIXED: 137, RELATIVE: 38, BOTH: 77})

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
            self.assertEqual(label(t, cut, review), "EX")
            self.assertEqual(label(t, cut), "EX")
            with self.assertRaises(ValueError):
                label(t % 4 + 1, cut, review)
            with self.assertRaises(ValueError):
                label(t, cut - 1, review)

    def test_current_grades_and_earlier_v3_notes_are_readable(self):
        path = ROOT / "Rankings/战士/骑兵.md"
        original = path.read_text("utf8")
        review = parse_overall_review(path)
        from tools.ranking_scale import BAND_MARKER
        self.assertEqual(review.rows[0].band_label, "S")
        self.assertIn(section({t: self.checked["Fighter/Cavalier/XGE", t] for t in range(1, 5)}), original)
        old = original.replace(BAND_MARKER, "").replace("2026-12-05-linear-v3", "2026-12-05-linear-v2")
        import re
        for t in range(1,5):
            p=review.rows[t-1].percentile
            legacy="D C B B+ A- A A+ S- S S+".split()[sum(p>=h for h in (20,40,50,60,200/3,220/3,80,260/3,280/3))]
            tag="S-（双重临界）" if t==1 else legacy
            old=re.sub(rf"(?m)^(\| Tier {t}（[^）]+） \| )[^|]+ \|",lambda m:m[1]+tag+" |",old)
        self.assertEqual(parse_overall_review_text(old).rows[0].rank, "S-")
        for bad in (original.replace(BAND_MARKER,"<!-- overall_bands: unknown -->"),
                    original.replace("| S | 43.854", "| S（双重临界） | 43.854")):
            with self.assertRaises(ValueError):
                parse_overall_review_text(bad)
