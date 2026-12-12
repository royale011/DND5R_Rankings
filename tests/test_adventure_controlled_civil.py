"""One verified, cold four-tier fixture for all civil positive/negative arms."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure.live_pilot import ROOT


class CivilRoutes(unittest.TestCase):
    def test_bulk_controlled_routes(self):
        with tempfile.TemporaryDirectory() as work:
            # Release the source-build process before starting Node; the only
            # thing passed across this boundary is the verified edition path.
            out = Path(subprocess.check_output([
                sys.executable, '-B', '-m', 'strength.adventure.controlled_edition', '--work', work,
            ], cwd=ROOT, text=True).strip())
            subprocess.run(['node', '--v8-pool-size=1', str(ROOT/'tests/adventure_controlled_civil.mjs'),
                            str(out)], check=True, cwd=work)
