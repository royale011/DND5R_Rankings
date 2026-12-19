"""Cold public-source 4D conditional segment, not a scored encounter."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from strength.adventure import workshop_edition, workshop_rules
from strength.adventure.live_pilot import ROOT, sha, tree


class Workshop(unittest.TestCase):
    def test_cold_workshop(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1'):
            out = workshop_edition.build(tmp)
            packet = json.loads((out/'workshop.json').read_bytes())
            parent = out.parent/packet['native']
            before = tree(parent)
            self.assertEqual(out.name, sha((out/'manifest.json').read_bytes()))
            self.assertEqual(packet['picks'], workshop_edition.PICKS)
            self.assertFalse(packet['rankEligible'])
            self.assertEqual(packet['producer'], sha(Path(workshop_edition.__file__).read_bytes()))
            for key,(file,pointer,obj,_) in workshop_rules.PINS.items():
                row = packet['rules'][key]
                self.assertEqual(row['ref'], '5etools-src/data/'+file+'#'+pointer)
                self.assertEqual(row['objectSha256'], obj)
                self.assertEqual(row['documentSha256'], workshop_rules.DOCS[file])
            subprocess.run(['node','--v8-pool-size=1','tests/adventure_workshop.mjs',str(out)], cwd=ROOT, check=True, timeout=110)
            self.assertEqual(tree(parent), before)


if __name__ == '__main__':
    unittest.main()
