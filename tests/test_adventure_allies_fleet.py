import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import allies_fleet_edition as edition
from strength.adventure.live_pilot import ROOT, tree


class AlliesFleet(unittest.TestCase):
    def test_cold_child_and_unchanged_parent_entry(self):
        with tempfile.TemporaryDirectory() as work:
            child = edition.build(work)
            evidence = json.loads((child/'adventure/allies-fleet.json').read_bytes())
            parent = child.with_name(evidence['parent'])
            baseline, downstream = tree(parent), tree(child)
            for path, snapshot in ((parent, baseline), (child, downstream)):
                self.assertEqual(path.name, snapshot['manifest.json'])
                self.assertEqual(json.loads((path/'manifest.json').read_bytes()),
                                 {k:v for k,v in snapshot.items() if k != 'manifest.json'})
            modified = {k for k, v in baseline.items() if downstream[k] != v}
            self.assertEqual(modified, {'adventure/allies.mjs', 'adventure/allies_transit.mjs', 'packet.json', 'manifest.json'})
            for name, key in (('allies.mjs', 'transit'), ('allies_transit.mjs', 'mechanisms')):
                self.assertEqual(evidence[key+'Before'], baseline['adventure/'+name])
                self.assertEqual(evidence[key+'After'], downstream['adventure/'+name])
            for test, bundle in (('adventure_allies.mjs', parent), ('adventure_allies.mjs', child),
                                 ('adventure_allies_fleet.mjs', child)):
                subprocess.run(['node', '--v8-pool-size=1', '--test-concurrency=1',
                                str(ROOT/'tests'/test), str(bundle)], check=True)
            self.assertEqual(tree(parent), baseline)
            self.assertEqual(tree(child), downstream)
            print('3C fleet:', child.name, 'parent:', parent.name, flush=True)
