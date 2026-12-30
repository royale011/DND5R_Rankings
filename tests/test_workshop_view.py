import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import workshop_view as site


class ClockView(unittest.TestCase):
    def test_page_rebuilt_from_both_teams(self):
        self.assertEqual(site.page(), site.PAGE.read_bytes())
        t = site.panel()
        self.assertEqual(len(t), 72)
        first, second = t["square/Cleric/two"], t["square/Cleric/after"]
        self.assertEqual(
            (first["crossed"], first["certified"], first["met5"]), (64, 53, 7)
        )
        self.assertEqual(
            (second["crossed"], second["certified"], second["met5"]), (64, 60, 44)
        )
        self.assertGreater(second["localLow"], first["localHigh"])
        self.assertLess(
            second["localHigh"] - t["square/Ref/after"]["localLow"],
            first["localLow"] - t["square/Ref/two"]["localHigh"],
        )
        self.assertEqual(
            t["square/Cleric/one"]["crossed"] - t["alternating/Cleric/one"]["crossed"],
            1,
        )

    def test_corrupt_comparison_rejected(self):
        with TemporaryDirectory() as folder:
            p = Path(folder)
            (p / "summary.json").write_bytes(
                (site.data.PUBLIC / "summary.json").read_bytes()
            )
            (p / "teams.csv").write_bytes(b"incomplete")
            with self.assertRaises(ValueError):
                site.panel(p)
