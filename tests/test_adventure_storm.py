"""Cold source Actors, real rest/payment IO and conditional 2D causal chain."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import storm_edition
from strength.adventure.live_pilot import ROOT, sha, tree


class SourceStorm(unittest.TestCase):
    def test_cold_rescue_resources_and_two_distinct_gems(self):
        with tempfile.TemporaryDirectory() as work:
            out = storm_edition.build(work)
            body = json.loads((out/'storm.json').read_bytes())
            native = out.parent/body['native']
            frozen = tree(native)
            self.assertEqual(body['picks'], storm_edition.DEFAULT)
            self.assertEqual(body['producer'], sha(Path(storm_edition.__file__).read_bytes()))
            self.assertEqual(body['rules']['Commoner']['row']['hp']['average'], 4)
            self.assertEqual(body['rules']['Knight']['row']['hp']['average'], 52)
            for key, (file, pointer, digest) in storm_edition.PINS.items():
                self.assertEqual(body['rules'][key]['ref'], '5etools-src/data/'+file+'#'+pointer)
                self.assertEqual(body['rules'][key]['sha256'], digest)
            self.assertEqual({v['scores'][0] for v in body['growth'].values()}, {8})
            self.assertEqual(body['growth']['Rogue:10:0:0:0:0']['sleightModifier'], 13)
            self.assertEqual(sha((out/'session.mjs').read_bytes()), body['derivedSession']['sha256'])
            subprocess.run(['node','tests/adventure_storm.mjs',str(out)], cwd=ROOT, check=True, timeout=90)
            self.assertEqual(tree(native), frozen)


if __name__ == '__main__':
    unittest.main()
