"""Check the L13 proof, including misses, without a private roster or a native build."""

import os
import subprocess
import sys
import unittest
from pathlib import Path


class WeaponReplay(unittest.TestCase):
    def test_rebuild_from_traces(self):
        root = Path(__file__).resolve().parents[1]
        lab = root / "tools/adventure_weapons"
        env = {
            **os.environ,
            "DND5R_SOURCE_ONLY_ROSTER": "1",
            "PYTHONPATH": os.pathsep.join(
                map(
                    str,
                    (
                        lab,
                        root / "tools/adventure_anchors",
                        root / "tools/adventure_exact",
                        root,
                        root / "tests",
                    ),
                )
            ),
        }
        result = subprocess.run(
            [sys.executable, "-B", str(lab / "checks.py")],
            cwd=root,
            env=env,
            capture_output=True,
            check=False,
            timeout=150,
        )
        self.assertEqual(
            result.returncode, 0, result.stderr.decode(errors="replace")[-2200:]
        )


if __name__ == "__main__":
    unittest.main()
