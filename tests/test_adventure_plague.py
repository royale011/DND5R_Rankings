"""Run the scene and independent boundary contracts on one fresh, verified Cold."""
import json
import subprocess
import tempfile
import unittest

from strength.adventure import plague_edition, plague_rules
from strength.adventure.live_pilot import ROOT, HERE, sha, tree


class PlagueCold(unittest.TestCase):
    def test_cold_logistics_and_individual_care(self):
        with tempfile.TemporaryDirectory() as tmp:
            edition = plague_edition.build(tmp)
            manifest = (edition / 'manifest.json').read_bytes()
            self.assertEqual(sha(manifest), edition.name)
            expected = {**json.loads(manifest), 'manifest.json': edition.name}
            self.assertEqual(tree(edition), expected)
            for name in (*plague_edition.MODULES, 'casting_inventory.mjs', 'turn_authority.mjs', 'native_payments.mjs'):
                self.assertEqual((edition/'adventure'/name).read_bytes(), (HERE/name).read_bytes())
            rules = json.loads((edition/'adventure/plague-rules.json').read_bytes())
            self.assertEqual(rules, plague_rules.evidence())
            self.assertEqual(len(rules['rules']), 38)
            print('Cold manifest:', edition.name, flush=True)
            for suite in ('adventure_plague', 'adventure_plague_boundaries'):
                subprocess.run(['node', '--v8-pool-size=1', f'tests/{suite}.mjs', str(edition)],
                               cwd=ROOT, check=True, timeout=90)
                self.assertEqual(tree(edition), expected)


if __name__ == '__main__':
    unittest.main()
