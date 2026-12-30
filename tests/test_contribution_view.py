import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import contribution_view as ui


class OfflineResults(unittest.TestCase):
    def test_sealed_offline_data(self):
        raw = ui.page()
        self.assertEqual(raw, ui.PAGE.read_bytes())
        rows = json.loads(
            re.search(rb'id="evidence" type="application/json">([^<]+)</script>', raw)[
                1
            ]
        )
        self.assertEqual(len(rows), 126)

        def counts(who, mode):
            return [
                sum(s)
                for s in zip(*rows[f"{who}/between/{mode}"]["panels"], strict=True)
            ]

        self.assertEqual(counts("Cleric", "direct"), [126, 120, 56, 8])
        self.assertEqual(counts("Cleric", "posted"), [126, 127, 61, 1])
        self.assertEqual(counts("Ref", "posted"), [109, 126, 72, 2])
        self.assertEqual(rows["Ref/early/signal"]["use"], 0)
        self.assertEqual(rows["Cleric/early/signal"]["answer"], 29)
        self.assertEqual(rows["Cleric/late/link"]["link"], 128)

    def test_mixed_releases_fail(self):
        with TemporaryDirectory() as path:
            root = Path(path)
            for f in ("pairs.csv", "teams.csv", "summary.json"):
                (root / f).write_bytes((ui.coord_report.PUBLIC / f).read_bytes())
            with (root / "teams.csv").open("ab") as f:
                f.write(b"\n")
            with self.assertRaises(ValueError):
                ui.dataset(root)
