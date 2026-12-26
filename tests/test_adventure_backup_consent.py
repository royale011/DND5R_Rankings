"""A volunteer has to be willing and available when the Wizard actually leaves."""

import csv
import unittest
from copy import deepcopy

from strength.adventure import backup_consent_report as study


class Return(unittest.TestCase):
    def test_verified_comparison(self):
        proof = study.verify()
        self.assertFalse(proof["rankEligible"])
        self.assertEqual(proof["records"], 640)
        self.assertEqual(proof["grid"], {"primary": "square", "quarantined": {}})
        with (study.PUBLIC / "comparison.csv").open(encoding="utf-8-sig") as src:
            rows = list(csv.DictReader(src))
        for row in rows:
            self.assertEqual(
                int(row["gestures"]), 102 if row["block"] == "earlier" else 24
            )
            self.assertLessEqual(int(row["secondOnBoard"]), int(row["twoVolunteers"]))
            if row["block"] == "earlier":
                self.assertEqual(
                    [
                        int(row[k])
                        for k in (
                            "actionConfirmed",
                            "gestureConfirmed",
                            "openConfirmed",
                            "restored",
                        )
                    ],
                    [15, 12, 16, 3],
                )

    def test_recheck_two_offers_before_teleporting(self):
        data = study.store.restore(study.PUBLIC)
        m, _, _, jobs = next(study.study.groups())
        for seed in (12104038, 15634202, 89251211):
            i = next(i for i, q in enumerate(jobs) if q["world"]["seed"] == seed)
            former = data[m][i]
            current = data[m + "-both"][i]
            study.free_seats(m, jobs[i], current, former)
            self.assertIsNone(former["vane"])
            self.assertIs(current["vane"], True)
            self.assertEqual([x[0] for x in current["gestures"]], ["warlock", "rogue"])
            self.assertEqual(
                current["relief"]["mission"]["passengers"], ["wizard", "rogue"]
            )
            self.assertEqual(current["slots"][2][2], 0)
            fraud = deepcopy(current)
            fraud["gestures"].pop()
            with self.assertRaises(ValueError):
                study.free_seats(m, jobs[i], fraud, former)
            fraud = deepcopy(current)
            fraud["gestures"][1][4] = 0
            with self.assertRaises(ValueError):
                study.free_seats(m, jobs[i], fraud, former)
            with self.assertRaises(ValueError):
                study.audit.inspect(m, False, jobs[i], current, gesture=True)
