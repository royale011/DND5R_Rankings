"""All estimates use isolated inputs. No test modifies a publication or calls a full simulator."""

import os
import subprocess
import sys
import unittest
from pathlib import Path


class ProposedBudgets(unittest.TestCase):
    def test_held_panels_and_schedules(self):
        owner = Path(__file__).resolve().parents[1]
        root = Path.cwd()
        libs = (
            owner / "tools/adventure_sampling",
            root / "tools/adventure_panel",
            root,
            root / "tests",
        )
        r = subprocess.run(
            [sys.executable, "-B", str(owner / "tests/check_adventure_sampling.py")],
            cwd=root,
            capture_output=True,
            check=False,
            timeout=160,
            env={
                **os.environ,
                "PYTHONPATH": os.pathsep.join(map(str, libs)),
                "PYTHONDONTWRITEBYTECODE": "1",
            },
        )
        self.assertEqual(r.returncode, 0, r.stderr.decode(errors="replace")[-1900:])
