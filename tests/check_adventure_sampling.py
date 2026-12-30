"""Read only the compact public witnesses, no personal data or warm caches."""

import csv
import json
import lzma
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

import budget_score as sc
import certify
import checkpoint as cp
import checks
import combined
import play_budget
import rescue_trial
import rotations
import withheld
from project import csv_bytes

from strength.adventure.validation import encode

DATA = Path(__file__).resolve().parents[1] / "docs/work-notes/sampling-20261229"


def load(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class CalibratedPanels(unittest.TestCase):
    def test_different_people(self):
        original = set(play_budget.SUBJECTS)
        a, b = map(set, (withheld.identities(), withheld.identities(True)))
        self.assertEqual(len(a | b | original), 42)
        self.assertEqual({v.split("/")[0] for v in a}, {v.split("/")[0] for v in b})

    def test_all_checkpoints_against_signed_days(self):
        for group in ("", "validation", "challenge"):
            home = DATA / group
            panel = checks.controls(home, DATA if group else None, group == "challenge")
            with tempfile.TemporaryDirectory() as t:
                q = Path(t)
                checks.rates(*panel, home, q)
                combined.explore(*panel, q)
                self.assertEqual(
                    (q / "combined.csv").read_bytes(),
                    (home / "combined.csv").read_bytes(),
                )
                if (q / "combined-pairs.csv").exists():
                    self.assertEqual(
                        (q / "combined-pairs.csv").read_bytes(),
                        (home / "combined-pairs.csv").read_bytes(),
                    )
            summary = {r["policy"]: r for r in load(home / "study.csv")}
            self.assertEqual(int(summary["exact"]["maxPP"].split(".")[0]), 0)
            self.assertEqual(int(summary["exact"]["gradeChanges"]), 0)
            self.assertEqual(int(summary["exact"]["rankReversals"]), 0)
            guarded = load(home / "combined.csv")
            for r in guarded:
                self.assertLessEqual(int(r["confirmed"]), int(r["nominal"]))
                self.assertEqual(r["rankEligible"], "False")
            if group == "challenge":
                self.assertEqual(summary["repeat"]["rankReversals"], "1")
                self.assertEqual(guarded[0]["order"], "1")
            if not group:
                self.assertEqual(summary["guard"]["gradeChanges"], "1")

    def test_no_change_in_a_prefix_does_not_exclude_a_rare_event(self):
        values = [0] * 104 + [F(1, 3)] * 182
        self.assertGreater(cp.trial_teams(values), 104)
        self.assertEqual(cp.trial_teams([0] * 286), 286)
        self.assertEqual(cp.decision([[1, 1], [1, 1]], nmax=32, ceiling=0.5)[0], False)
        self.assertTrue(cp.decision([[1] * 16, [1] * 16], nmax=32, ceiling=0.5)[0])
        with self.assertRaises(ValueError):
            cp.trial_teams(values[:-1])
        with self.assertRaises(ValueError):
            cp.decision([[1], [1, 2]], nmax=32, ceiling=0.5)
        self.assertEqual(cp.flip(0, 0.3), "missed")
        self.assertEqual(cp.flip(0.3, 0), "extra")

    def test_resume_stops_use_only_a_prefix(self):
        actors, curves, bank = checks.controls(DATA)
        q = sc.world(actors, curves, bank)
        t = next(k for k, v in q.items() if v.stop("repeat")["n"] < 2048)
        s = q[t]
        a = s.stop("repeat")
        cutoff = a["n"] // 64
        changed = {
            lv: [col[:cutoff] + [100.0] * (32 - cutoff) for col in rows]
            for lv, rows in s.grid.items()
        }
        paired = sc.Series(s.model, s.t, s.curve, changed)
        self.assertEqual(a, paired.stop("repeat"))
        self.assertNotEqual(s.sample(2048)["score"], paired.sample(2048)["score"])
        self.assertEqual(certify.watch(s, a["n"]), certify.watch(paired, a["n"]))
        with self.assertRaises(ValueError):
            sc.raw_index({"rows": [[5, 3, "base", "0" * 64, [[0] * 31] * 20]]})
        row = [5, 3, "base", "0" * 64, [[0] * 32] * 20]
        with self.assertRaises(ValueError):
            sc.raw_index({"rows": [row, row]})

    def test_timed_projections(self):
        for group, files in [
            ("", ["actual.json", "resident.json", "confirm.json", "reverse.json"]),
            ("challenge", ["confirm.json", "reverse.json"]),
        ]:
            folder = DATA / group
            p = checks.controls(folder, DATA if group else None, bool(group))
            self.assertEqual(
                csv_bytes(checks.timings(folder, *p, files)),
                (folder / "elapsed.csv").read_bytes(),
            )
        actual = checks.load(DATA / "actual.json")
        held = checks.load(DATA / "resident.json")
        fast = checks.load(DATA / "confirm.json")
        expected = {(v["identity"], v["policy"]): v["receipt"] for v in actual}
        for row in held + fast:
            k = (row["identity"], row["policy"])
            if k in expected:
                self.assertEqual(row["receipt"], expected[k])

    def test_transfer_scenarios(self):
        series = json.loads(lzma.decompress((DATA / "trios.json.xz").read_bytes()))
        mine = {(key, v): tuple(map(F, r)) for key, v, r in series}
        self.assertEqual(len(mine), 547)
        groups = {"3A": mine, **rotations.tests()}
        summary = []
        for k, rows in groups.items():
            for mode in ("26", "52", "adaptive", "286"):
                _, r = rotations.comparison(k, mode, rows)
                summary.append(r)
        self.assertEqual(summary[0]["reverse"], 15)
        self.assertLess(summary[0]["maxReversedPP"], 0.033)
        self.assertEqual(csv_bytes(summary), (DATA / "teams.csv").read_bytes())
        mine = load(DATA / "mine.csv")
        self.assertEqual(len(mine), 24)
        self.assertTrue(
            any(int(r["reverse"]) for r in mine if r["policy"] == "adaptive")
        )
        self.assertTrue(
            all(
                int(r["reverse"]) == 0 and float(r["worstPP"]) == 0
                for r in mine
                if r["policy"] == "286"
            )
        )

    def test_rescue(self):
        runs = checks.load(DATA / "holds.json")["measured"]
        self.assertEqual(runs["exact"]["paths"], 970112)
        self.assertEqual(runs["growing"]["paths"], 951808)
        with tempfile.TemporaryDirectory() as f:
            trial = Path(f)
            for k, rec in runs.items():
                (trial / k).mkdir()
                (trial / k / "timing.json").write_bytes(encode(rec))
            rescue_trial.analyze(trial, trial)
            for name in ("holds.json", "rescue.csv"):
                self.assertEqual(
                    (trial / name).read_bytes(), (DATA / name).read_bytes()
                )
        self.assertTrue(
            any(
                row["direction"] == "opposite"
                for row in load(DATA / "rescue.csv")
                if row["series"] == "56000000" and row["plan"] == "quarter"
            )
        )

    def test_view_and_queue_turnaround(self):
        import dashboard

        self.assertEqual((DATA / "screen.html").read_text(), dashboard.published(DATA))
        self.assertEqual(
            (DATA / "latency.csv").read_bytes(),
            csv_bytes(dashboard.prices(DATA) + dashboard.prices(DATA / "challenge")),
        )
        self.assertEqual(
            (DATA / "protection.csv").read_bytes(),
            csv_bytes(
                [checks.figures(DATA, k) for k in ("", "validation", "challenge")]
            ),
        )
        self.assertTrue(
            all(0 < float(v["fraction"]) <= 1 for v in load(DATA / "latency.csv"))
        )
        for home in (DATA, DATA / "challenge"):
            runs = [checks.load(home / n) for n in ("confirm.json", "reverse.json")]
            keys = [(v["identity"], v["policy"]) for v in runs[0]]
            self.assertEqual(
                keys, list(reversed([(v["identity"], v["policy"]) for v in runs[1]]))
            )


if __name__ == "__main__":
    unittest.main()
