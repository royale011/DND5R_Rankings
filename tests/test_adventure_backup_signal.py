"""Visibility is information. Seeing a hit is not evidence of collapse."""

import csv
import unittest
from copy import deepcopy

from strength.adventure import backup_signal_report as study


class Alert(unittest.TestCase):
    def test_new_openings(self):
        record = study.verify()
        self.assertFalse(record["rankEligible"])
        self.assertEqual(record["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual((record["episodes"], record["reused"]), (896, 1024))
        with (study.PUBLIC / "signals.csv").open(encoding="utf-8-sig") as src:
            rows = list(csv.DictReader(src))
        self.assertEqual(len(rows), 30)
        for m in ("square", "alternating"):
            subset = {(r["panel"], r["arm"]): r for r in rows if r["grid"] == m}
            for key, counts in (
                (("earlier", "standard"), (205, 15, 92)),
                (("earlier", "collapse"), (170, 6, 98)),
                (("new-signal", "collapse"), (43, 5, 18)),
                (("new-signal", "standard"), (54, 4, 21)),
            ):
                r = subset[key]
                self.assertEqual(
                    tuple(
                        int(r[k]) for k in ("departures", "retrieved", "rescuerDead")
                    ),
                    counts,
                )
                self.assertEqual(
                    int(r["departures"]), int(r["responded"]) + int(r["overdue"])
                )
            self.assertEqual(int(subset["earlier", "standard"]["initialBreath"]), 256)
            self.assertEqual(int(subset["earlier", "stay"]["departures"]), 0)

    def test_disallow_leaking_harm_into_the_other_arm(self):
        runs = study.archive.restore(study.PUBLIC)
        m, fall, _, _, qs = next(g for g in study.signal.requests() if g[1])
        played = runs[study.report.label(m, fall)]
        q, r = next(
            (q, v) for q, v in zip(qs, played, strict=True) if v["backup"]["signal"]
        )
        self.assertTrue(fall)
        study.audit.inspect(m, False, q, r, collapse=True)
        with self.assertRaises(ValueError):
            study.audit.inspect(m, False, q, r, collapse=False)
        fraud = deepcopy(r)
        fraud["backup"]["signal"] -= 6
        with self.assertRaises(ValueError):
            study.audit.inspect(m, False, q, fraud, collapse=True)
