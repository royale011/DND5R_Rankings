"""Nine actual subclass producers, plus negative controls for the two ledgers."""

import json
import unittest
from copy import deepcopy
from dataclasses import replace

from strength.adventure import field_origins, inputs
from strength.adventure import school_growth as growth
from strength.adventure import school_receipts as audit
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest

KEY = "Wizard/Abjurer/XPHB"


class SchoolRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.modules = cls.enterClassContext(inputs.full_vocabulary())
        cls.paths, cls.evidence = growth.rebuild(cls.modules)
        eligible, cls.evidence["evocation"] = growth.adept_ledger(cls.modules)
        cls.eligible = staticmethod(eligible)

    def choice(self, level, sheet, feat=False):
        for _, group in field_origins.branches(self.modules, KEY, level, False):
            for c, raw, profile in group:
                if c.sheet == sheet and bool(c.feat_at) == feat:
                    return c, raw, profile
        self.fail("missing live option")

    def record(self, lv, scout, feat=False):
        sheet = growth.SHEETS[int(scout)]
        c, raw, profile = self.choice(lv, sheet, feat)
        return audit.snapshot(c, raw, profile, self.paths[KEY, sheet], self.eligible)

    def test_all_books_partition_paid_and_free_picks(self):
        self.assertEqual(len(self.paths), 18)
        for (key, sheet), entry in self.paths.items():
            rows = entry["journal"]
            self.assertEqual([len(r["class"]) for r in rows], [6] + [2] * 19)
            owned = [v for r in rows for kind in ["class", "school"] for v in r[kind]]
            self.assertEqual(len(owned), len(set(owned)))
            self.assertEqual(len(owned), 44 if key.endswith("/FRHoF") else 53)
            self.assertEqual("Silvery Barbs" in rows[1]["class"], sheet == growth.SHEETS[1])
            self.assertEqual("Feather Fall" in rows[1]["class"], sheet == growth.SHEETS[0])

    def test_wrong_rank_early_pick_wrong_school_and_duplicate_fail(self):
        path = self.paths[KEY, growth.SHEETS[0]]
        table = self.modules[2].inputs
        import recon_cards

        slots = [recon_cards.slots("Wizard", lv) for lv in growth.LEVELS]
        self.assertEqual(table.SPELL["Counterspell"]["level"], 3)
        for damage in ["late", "duplicate", "rank", "school", "extra"]:
            rows = deepcopy(path["journal"])
            prints = deepcopy(self.evidence["prints"])
            if damage == "late":
                rows[2], rows[3] = rows[3], rows[2]
            if damage == "duplicate":
                rows[1]["class"][0] = rows[0]["class"][0]
            if damage == "rank":
                prints[rows[0]["class"][0]]["rank"] = 9
            if damage == "school":
                prints[rows[2]["school"][0]]["school"] = "T"
            if damage == "extra":
                rows[2]["school"].pop()
            with self.subTest(damage=damage), self.assertRaises(ValueError):
                growth.validate_growth(rows, "A", slots, [6] + [2] * 19, prints)

    def test_fixed_features_do_not_erase_a_book_position(self):
        ten = self.record(10, True)
        self.assertEqual((ten["unused"], len(ten["ordinary"]), ten["capacity"]), (1, 14, 15))
        self.assertEqual(ten["overlap"], ["Dispel Magic"])
        self.assertNotIn("Dispel Magic", ten["possibleInBook"])
        self.assertNotIn("Counterspell", ten["possibleInBook"])
        self.assertIn("Knock", ten["possibleInBook"])
        self.assertNotIn("Knock", ten["ordinary"])
        late = self.record(18, True)
        self.assertEqual(late["overlap"], ["Comprehend Languages"])
        self.assertIn("Comprehend Languages", late["mastery"])
        self.assertNotIn("Comprehend Languages", late["ordinary"])
        bonus = self.record(20, True, True)
        self.assertEqual(bonus["overlap"], ["Comprehend Languages", "Wall of Force"])
        self.assertEqual(bonus["unused"], 2)

    def test_spent_feat_not_a_new_free_acquisition(self):
        ordinary = self.record(10, False)
        bought = self.record(10, False, True)
        self.assertEqual(ordinary["unused"], 0)
        self.assertEqual(bought["journal"], ordinary["journal"])
        self.assertEqual(bought["byFeat"], ["Fireball", "Wall of Force"])
        self.assertFalse(set(bought["ordinary"]) & set(bought["alwaysFromFeat"]))
        c, raw, profile = self.choice(10, growth.SHEETS[0], True)
        with self.assertRaises(ValueError):
            self.eligible(replace(c, variant="标准"), raw, profile)

    def test_missing_trigger_no_counterfeit_source(self):
        c, raw, profile = self.choice(10, growth.SHEETS[1])
        book = self.paths[KEY, c.sheet]
        bad = deepcopy(profile)
        bad["releasable"] = ["Feather Fall" if n == "Silvery Barbs" else n for n in profile["releasable"]]
        with self.assertRaises(ValueError):
            audit.snapshot(c, raw, bad, book, self.eligible)
        high = book["high"]
        prints = deepcopy(self.evidence["prints"])
        prints[high["mastery"][0]]["time"] = [{"unit": "bonus", "number": 1}]
        with self.assertRaisesRegex(ValueError, "action"):
            growth.high_choices(book["journal"], high["mastery"], high["signature"], prints)

    def test_ambiguous_history_intersection_and_changed_identity(self):
        c, raw, profile = self.choice(10, growth.SHEETS[1])
        real = audit.snapshot(c, raw, profile, self.paths[KEY, c.sheet], self.eligible)
        alternate = deepcopy(real)
        alternate["ordinary"].remove("Dimension Door")
        alternate["ordinary"].append("Knock")
        alternate["possibleInBook"].remove("Knock")
        alternate["possibleInBook"].append("Dimension Door")
        key = KEY, 10, 2, 0
        row = {"key": KEY, "level": 10, "f": 2, "a": 0, "source": "s", "digest": "d", "profile": profile}
        old = {key: ("s", "d", {"Dimension Door", "Shield"})}
        self.assertEqual(audit.resolve(row, [real, alternate], old)["located"], ["Shield"])
        with self.assertRaisesRegex(ValueError, "foreign option"):
            audit.resolve({**row, "source": "other"}, [real], old)

    def test_archive_matches_sources_and_report(self):
        root = ROOT / "docs/work-notes/adventure-policy-evidence/school-books-20261213"
        report = json.loads((root / "report.json").read_bytes())
        books = json.loads((root / "books.json").read_bytes())
        options = list(map(json.loads, (root / "options.jsonl").read_bytes().splitlines()))
        self.assertEqual(digest(self.evidence), digest(books))
        self.assertEqual(report["prior"], sha(audit.PRIOR.read_bytes()))
        self.assertEqual(report["journals"], digest(books))
        self.assertEqual(report["records"], digest(options))
        self.assertEqual(report["table"], sha(audit.rollup(options)))
        self.assertEqual((root / "positions.csv").read_bytes(), audit.rollup(options))
        self.assertFalse(report["paymentAuthority"] or report["rankingEligible"])
        self.assertEqual(report["remainingNames"] + report["covered"]["located"], report["originalNames"])
        self.assertEqual(report["remainingOptions"] + report["covered"]["cleared"], report["originalOptions"])
        self.assertEqual(sum(len(r["histories"]) for r in options), 1280)
        self.assertEqual(len(options), 1180)
        self.assertEqual(sum(r["unused"] for r in report["vacancies"]), report["slotCount"])
        for name, value in report["programs"].items():
            self.assertEqual(sha((ROOT / "strength/adventure" / name).read_bytes()), value)
