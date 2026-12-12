"""Cold run of actual civil field deliveries from the child-only jobs entry."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure import field_edition, field_supply

ROOT = Path(__file__).resolve().parents[1]


class FieldSupply(unittest.TestCase):
    def test_cold_civil_field(self):
        picks = ('Rogue:3:0:0:0:0', 'Cleric:3:0:0:0:0', 'Rogue:11:0:0:0:0',
                 'Rogue:17:0:0:0:0', 'Cleric:17:0:0:0:0')
        env = dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1', PYTHONDONTWRITEBYTECODE='1',
                   NODE_OPTIONS='--v8-pool-size=1', UV_THREADPOOL_SIZE='1')
        with tempfile.TemporaryDirectory() as work:
            script = ('from strength.adventure.field_edition import build; import sys; '
                      'print(build(sys.argv[1],sys.argv[2:]))')
            out = Path(subprocess.check_output([sys.executable, '-B', '-c', script, work, *picks],
                                              cwd=ROOT, env=env, text=True, timeout=150).strip().splitlines()[-1])
            data = json.loads((out/'adventure/field.json').read_bytes())
            self.assertEqual(data['civilRules'], field_supply.evidence())
            self.assertEqual(len(data['prompts']), 136)
            parent = out.parent/data['parent']
            field_edition.verify(parent)
            field_edition.verify(out)
            self.assertNotEqual((parent/'adventure/casting_inventory.mjs').read_bytes(),
                                (out/'adventure/casting_inventory.mjs').read_bytes())
            self.assertFalse((parent/'adventure/field_supply.mjs').exists())
            parent.rename(parent.with_name('parent-not-mounted'))
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_field_supply.mjs', str(out), *picks],
                           cwd=ROOT, env=env, check=True, timeout=75)


if __name__ == '__main__':
    unittest.main()
