"""Review the published scenario-cost trial without rebuilding campaign scenarios."""

import os
import subprocess
import sys
import unittest
from pathlib import Path


class GatePayments(unittest.TestCase):
    def test_replay_receipts_and_refusals(self):
        root = Path(__file__).resolve().parents[1]
        pilot = root / "tools" / "adventure_tail"
        previous = root / "tools" / "adventure_exact"
        env = {
            **os.environ,
            "DND5R_SOURCE_ONLY_ROSTER": "1",
            "PYTHONPATH": os.pathsep.join(
                map(
                    str,
                    (
                        pilot,
                        root / "tools" / "adventure_resume",
                        root / "tools" / "adventure_branches",
                        root / "tools" / "adventure_anchors",
                        root / "tools" / "adventure_wait",
                        previous,
                        root,
                        root / "tests",
                    ),
                )
            ),
        }
        result = subprocess.run(
            [sys.executable, "-B", str(pilot / "checks.py")],
            cwd=root,
            env=env,
            check=False,
            capture_output=True,
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace")[-1600:])


if __name__ == "__main__":
    unittest.main()
