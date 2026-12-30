"""Fast independent rejection checks. Large cross-replays are run separately."""

import copy
import shutil
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import columns
import cross
import quiet
import report_wait as report
import vault
import windows

from strength.adventure.validation import encode

REPORT = report.PUBLIC


class Wait(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = report.load(REPORT)

    def test_complete(self):
        report.verify(REPORT)
        self.assertEqual(len(report.check(self.source)), 30)

    def test_strict_deadline_and_independent_orders(self):
        for idx in (0, 1, 2):
            bad = copy.deepcopy(self.source)
            info = bad["audit"][idx]["rows"][0][3][4]["spans"][0]
            info[2] = info[1]
            with self.assertRaises(ValueError):
                report.check(bad)

    def test_changed_clock_without_score_change(self):
        bad = copy.deepcopy(self.source)
        bad["audit"][1]["rows"][5][3][4]["spans"][1][6] = "2" * 64
        with self.assertRaises(ValueError):
            report.check(bad)

    def test_pinned_inputs(self):
        with self.assertRaises(ValueError):
            quiet.build(Path("unreviewed"), Path("/tmp"))
        bad = copy.deepcopy(self.source)
        bad["audit"][0]["rows"][0][2][1][1] = "1" * 64
        with self.assertRaises(ValueError):
            report.check(bad)

    def test_missing_normal(self):
        bad = copy.deepcopy(self.source)
        del bad["audit"][0]
        with self.assertRaises(ValueError):
            report.check(bad)

    def test_unseen_seeds(self):
        bad = copy.deepcopy(self.source)
        bad["held"]["inputs"][0] += 1
        with self.assertRaises(ValueError):
            report.check(bad)

    def test_missing_barrier(self):
        bad = copy.deepcopy(self.source)
        target = bad["stress"][0]["stats"]["spans"][0]
        target[1] += 12
        target[2] += 12
        target[3] += 1
        with self.assertRaises(ValueError):
            report.check(bad)

    def test_grid(self):
        bad = copy.deepcopy(self.source["windows"])
        bad["runs"][3][3] = "4" * 64
        with self.assertRaises(ValueError):
            cross.chase(bad)

    def test_unconscious_dragon(self):
        s = SimpleNamespace(
            truce=True,
            boss=SimpleNamespace(hp=0, stable=False, dead=False),
            asked=True,
            swallowed={2},
        )
        self.assertEqual(windows.option_key(s, "release"), "release")
        s.boss.stable = True
        self.assertEqual(windows.option_key(s, "release"), "cease")
        s.truce = False
        s.stance = SimpleNamespace(warning=False)
        self.assertEqual(windows.option_key(s, "release"), "release")
        s.swallowed.clear()
        self.assertEqual(windows.option_key(s, "release"), "appeal")
        s.asked = False
        self.assertEqual(windows.option_key(s, "release"), "sky")
        self.assertEqual(windows.option_key(s, "door"), "door")

    def test_late_cove_case(self):
        bad = copy.deepcopy(self.source["bayfull"])
        bad["attempts"][0]["events"][-1][0] += 1
        with self.assertRaises(ValueError):
            cross.cove(self.source["sea"], bad)

    def test_cardinality(self):
        bad = copy.deepcopy(self.source)
        bad["storage"]["rows"].pop()
        with self.assertRaises(ValueError):
            report.check(bad)

    def test_time_columns(self):
        rec = {"treatment": {}, "examination": {}}
        for p in columns.PATHS:
            *nodes, name = p.split(".")
            dest = rec[nodes[0]] if nodes else rec
            dest[name] = [[421, -0.0], [420, 0.0], [420, 0], [423, 0.12345678901234567]]
        original = encode([rec])
        self.assertEqual(
            columns.transform(columns.transform(original, inverse=False), inverse=True), original
        )
        rec["walks"][0][0] = 12.5
        with self.assertRaises(ValueError):
            columns.transform(encode([rec]), inverse=False)

    @unittest.skipUnless(shutil.which("zstd"), "optional codec")
    def test_archive(self):
        item = {
            "walks": [],
            "medical": [],
            "examination": {"travel": []},
            "treatment": {p.split(".")[1]: [] for p in columns.PATHS if p.startswith("treatment.")},
        }
        raw = encode([item])
        payload, n, _ = columns.package(raw, 9)
        self.assertEqual(columns.restore(payload, n, vault.sha(raw)), raw)
        with self.assertRaises(ValueError):
            columns.restore(payload, n, "0" * 64)
        with self.assertRaises(ValueError):
            columns.restore(b"X" + payload[1:], n, vault.sha(raw))


if __name__ == "__main__":
    REPORT = (
        Path(sys.argv.pop(1))
        if len(sys.argv) > 1 and not sys.argv[1].startswith("-")
        else report.PUBLIC
    )
    unittest.main()
