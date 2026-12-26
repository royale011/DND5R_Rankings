import csv
import json
import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength.adventure import school_capacity as study


class PreparationChoices(unittest.TestCase):
    def test_families_not_equal_votes(self):
        row = study.aggregate([(F(1, 4), (2, False, True, True)), (F(3, 4), (0, False, False, True))])
        self.assertEqual(row, (F(1, 4), F(1, 2), 0, F(1, 4), 1))
        with self.assertRaisesRegex(ValueError, "missing profile"):
            study.aggregate([(F(1, 4), (2, False, True, True))])

    def test_no_extra_before_memorize_spell(self):
        journal = {
            "j": {
                "identity": "A",
                "sheet": "s",
                "capacity": [1, 1, 1, 2, 2],
                "journal": [
                    {"level": 1, "class": ["Shield"], "school": []},
                    {"level": 4, "class": ["Knock"], "school": []},
                ],
            }
        }
        history = {
            "journal": "j",
            "sheet": "s",
            "ordinary": ["Shield"],
            "fixedByClass": [],
            "alwaysFromFeat": [],
            "possibleInBook": ["Knock"],
            "unused": 1,
        }
        row = {
            "identity": "A",
            "family": 1,
            "alternative": 0,
            "input": "p",
            "profile": "sha",
            "histories": [history],
        }
        card = {
            "key": "A",
            "f": 1,
            "a": 0,
            "source": "p",
            "digest": "sha",
            "profile": {
                "releasable": ["Shield"],
                "known": ["Shield"],
                "longBook": ["Knock"],
                "shortBook": [],
            },
        }
        self.assertEqual(
            study.opportunities(dict(row, level=4), dict(card, level=4), journal), (1, False, True, False)
        )
        card["profile"]["shortBook"] = ["Knock"]
        self.assertEqual(
            study.opportunities(dict(row, level=5), dict(card, level=5), journal), (1, False, True, True)
        )
        with self.assertRaisesRegex(ValueError, "availability"):
            study.opportunities(dict(row, level=4), dict(card, level=4), journal)
        wrong = deepcopy(row)
        wrong["histories"][0]["unused"] = 2
        with self.assertRaisesRegex(ValueError, "ledger"):
            study.opportunities(dict(wrong, level=5), dict(card, level=5), journal)

    def test_public_subclass_weights_and_denominator(self):
        with (study.ARCHIVE / "capacity.csv").open(encoding="utf-8-sig") as stream:
            _, *rows = csv.reader(stream)
        report = json.loads((study.ARCHIVE / "report.json").read_bytes())
        self.assertEqual(len(rows), 180)
        self.assertEqual(sum(int(v[2]) for v in rows), report["covered"]["options"])
        for v in rows:
            if int(v[1]) == 10:
                self.assertEqual(F(v[3]), F(71 if v[-1] == "Wizard/Abjurer/XPHB" else 21, 200))
                self.assertEqual(F(v[5]), 0)
                self.assertEqual(F(v[6]), F(v[3]))
                self.assertEqual(F(v[7]), 1)
