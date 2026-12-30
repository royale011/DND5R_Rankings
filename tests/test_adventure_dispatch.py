"""Verify roster coverage and reference receipts without running the host-specific benchmark."""

import os
import subprocess
import sys
import unittest
from pathlib import Path


class TerrainAndResume(unittest.TestCase):
    def test_readback(self):
        root = Path(__file__).resolve().parents[1]
        pilots = [
            root / "tools" / ("adventure_" + k)
            for k in ("dispatch", "resume", "branches", "anchors", "wait", "exact")
        ]
        env = {
            **os.environ,
            "PYTHONPATH": os.pathsep.join(map(str, (*pilots, root, root / "tests"))),
            "DND5R_SOURCE_ONLY_ROSTER": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        result = subprocess.run(
            [sys.executable, "-B", str(pilots[0] / "checks.py")],
            env=env,
            cwd=root,
            capture_output=True,
            timeout=120,
            check=False,
        )
        self.assertEqual(
            result.returncode, 0, result.stderr.decode(errors="replace")[-1800:]
        )


if __name__ == "__main__":
    unittest.main()
