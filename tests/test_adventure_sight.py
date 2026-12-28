"""Recheck the paired day records without a user-specific runtime."""

import os
import subprocess
import sys
import unittest
from pathlib import Path


class MapCosts(unittest.TestCase):
    def test_gated_reuse(self):
        root = Path(__file__).resolve().parents[1]
        libs = [
            root / "tools" / ("adventure_" + k)
            for k in (
                "sight",
                "costs",
                "scope",
                "options",
                "weapons",
                "dispatch",
                "resume",
                "branches",
                "anchors",
                "wait",
                "exact",
            )
        ]
        result = subprocess.run(
            [sys.executable, "-B", str(root / "tests/sight_replay_checks.py")],
            env={
                **os.environ,
                "PYTHONPATH": os.pathsep.join(map(str, (*libs, root, root / "tests"))),
                "PYTHONDONTWRITEBYTECODE": "1",
                "DND5R_SOURCE_ONLY_ROSTER": "1",
            },
            cwd=root,
            capture_output=True,
            timeout=120,
            check=False,
        )
        self.assertEqual(
            result.returncode, 0, result.stderr.decode(errors="replace")[-1900:]
        )
