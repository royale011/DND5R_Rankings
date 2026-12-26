from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from strength.adventure import respite_trials as trial
from strength.adventure.validation import verify_bundle


class Respite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        folder = trial.edition.build(Path(temp.name))
        names = {
            "screened",
            "outside",
            "outside-early",
            "split-watch",
            "not-enough-time",
            "declined",
            "no-helpers",
            "shopping",
            "short-cash",
            "fallen-rock",
            "retain",
            "picture-private",
            "first-only",
            "handoff",
            "refuse-passage",
        }
        cases = [r for r in trial.cases(622392) if r["label"] in names]
        cls.sample = {r["label"]: r for r in trial.one(folder, cases)}
        if set(cls.sample) != names:
            raise ValueError("missing real intervention")
        verify_bundle(folder.parent / trial.edition.PARENT, trial.edition.PARENT)
        verify_bundle(folder, folder.name)

    def test_earlier_pressure_is_not_current_authority(self):
        d = self.sample
        outside = d["outside"]
        self.assertEqual(outside["saved"], 3)
        self.assertTrue(any(t >= 18 for t in outside["arrived"]))
        self.assertIs(outside["vane"], True)
        self.assertEqual(trial.score(outside)[1:], (1, 1))
        self.assertEqual(d["declined"]["lost"], 3)
        self.assertEqual(trial.score(d["declined"])[1:], (0, F(7, 20)))
        partial = d["not-enough-time"]
        self.assertEqual(partial["lost"], 0)
        self.assertEqual(partial["saved"], 1)
        self.assertEqual(trial.score(partial)[1:], (F(13, 60), 1))
        self.assertIsNone(partial["vane"])
        self.assertIsNone(partial["brief"])

    def test_pouring_consumes_real_water_and_saves_time_not_more_people(self):
        d = self.sample
        a, b = d["outside"], d["outside-early"]
        self.assertEqual((a["saved"], b["saved"]), (3, 3))
        self.assertEqual((sum(a["water"].values()), sum(b["water"].values())), (5, 2))
        self.assertEqual(a["stocks"]["cleric"][2] - b["stocks"]["cleric"][2], 1)
        self.assertGreater(a["brief"], b["brief"])
        self.assertEqual(d["split-watch"]["stocks"]["cleric"][2], 3)
        self.assertEqual(d["no-helpers"]["saved"], 3)
        self.assertIsNone(d["no-helpers"]["vane"])

    def test_trip_rechecks_and_custody(self):
        d = self.sample
        self.assertTrue(d["shopping"]["vane"])
        self.assertEqual(d["shopping"]["purchased"], 1)
        self.assertEqual(d["short-cash"]["purchased"], 0)
        self.assertIs(d["handoff"]["vane"], True)
        self.assertEqual(
            d["fallen-rock"]["firstObserved"], d["retain"]["firstObserved"]
        )
        self.assertIsNotNone(d["fallen-rock"]["firstObserved"])
        for label in ("fallen-rock", "picture-private", "refuse-passage", "first-only"):
            row = d[label]
            self.assertIsNotNone(row["installed"][0])
            self.assertIsNone(row["installed"][1])
            self.assertIs(row["vane"], False)
        self.assertEqual([a[1] for a in d["picture-private"]["spells"]], ["Arcane Eye"])
        self.assertEqual([a[1] for a in d["fallen-rock"]["spells"]], ["Dimension Door"])

    def test_score_rejects_impossible_tallies(self):
        for saved, lost in ((1, 3), (4, 0), (2, True), (-1, 0)):
            with self.assertRaises(ValueError):
                trial.score(dict(saved=saved, lost=lost, seed=1, vane=False))

    def test_published_current_readings(self):
        from strength.adventure.respite_verify import verify_day

        self.assertEqual(verify_day(), 1024)
