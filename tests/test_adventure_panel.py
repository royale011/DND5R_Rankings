"""Unranked, full-budget crossover and preparation checks, isolated from other tools."""

import os
import subprocess
import sys
import unittest
from pathlib import Path


class ReferencePanel(unittest.TestCase):
    def test_paired_programs(self):
        owner = Path(__file__).resolve().parents[1]
        tools = owner / "tools/adventure_panel"
        root = Path.cwd()
        result = subprocess.run(
            [sys.executable, "-B", str(owner / "tests/check_adventure_panel.py")],
            cwd=root,
            env={
                **os.environ,
                "PYTHONPATH": os.pathsep.join(map(str, (tools, root, root / "tests"))),
                "PYTHONDONTWRITEBYTECODE": "1",
            },
            timeout=180,
            capture_output=True,
            check=False,
        )
        self.assertEqual(
            result.returncode, 0, result.stderr.decode(errors="replace")[-2200:]
        )
