"""The price check applies before the first turn in every original draw."""

import json
import lzma
import unittest
from collections import Counter
from copy import deepcopy

from strength.adventure import opening_review as review
from strength.adventure.captive_report import data


class FullDeck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with lzma.open(review.PUBLIC / review.TAPE) as f:
            stock, cards, cls.names, _ = json.loads(next(f))
            cls.deck, cls.mass = review.unpack(stock, cards, cls.names)
            _, cls.rows, *_ = json.loads(next(f))
        cls.party = [review.pack(p) if p else None for p in cls.names[0][2]]

    def test_preserve_original_draw_and_all_variants(self):
        self.assertEqual(len(self.mass), 548)
        self.assertEqual(
            Counter(k[1] for k, _ in self.deck),
            {"base": 13, "build": 10, "subclass": 439, "replacement": 1},
        )
        self.assertEqual(sum(bool(m["unlisted-class"]) for m in self.mass.values()), 85)
        self.assertEqual(
            sum(bool(m["defense"] + m["growth"]) for m in self.mass.values()), 30
        )
        self.assertEqual(len(review.probe.schedule(self.deck)), 13305)

    def test_no_free_spell_or_full_speed_plate(self):
        for name, kind in [
            ("Wizard/Theurgy/Forge Domain/XGE", "base"),
            ("Cleric/Forge Domain/XGE", "mobile"),
            ("Cleric/Nature Domain/PHB", "base"),
            (review.supply.SCALES, "base"),
        ]:
            ix = next(i for i, (k, _) in enumerate(self.deck) if k[0] == name)
            row = next(x for x in self.rows if x[0][1] == ix and x[0][-1] == kind)
            spec = row[0]
            out = review.check_run(row, spec, self.deck, self.party)
            self.assertTrue(all("finish" not in z and "low" not in z for z, _ in out))
            change = deepcopy(row)
            live = change[-1][0][0]
            if name.startswith("Cleric"):
                live[1] = 50 - live[1]
            else:
                live[2] = [] if live[2] else [["Mage Armor", 1]]
            with self.assertRaises(ValueError):
                review.check_run(change, spec, self.deck, self.party)
            change = deepcopy(row)
            change[1][0] += 100
            with self.assertRaises(ValueError):
                review.check_run(change, spec, self.deck, self.party)

    def test_paired_days(self):
        self.assertEqual(review.verify(), 4)
        sheet = data(review.PUBLIC / "road.csv.gz")
        self.assertEqual(len(sheet), 934)
        self.assertTrue(all(r["rankEligible"] == "False" for r in sheet))
        self.assertEqual(min(int(r["margin"]) for r in sheet), 68)
        for x in data(review.PUBLIC / "armor.csv"):
            pair = {
                r["kit"]: r
                for r in sheet
                if r["identity"] == x["identity"] and r["grid"] == x["grid"]
            }
            for key in ("first", "dead", "unknown", "transfer"):
                self.assertEqual(
                    int(x[key + "plus"]) - int(x[key + "minus"]),
                    int(pair["mobile"][key]) - int(pair["base"][key]),
                )
