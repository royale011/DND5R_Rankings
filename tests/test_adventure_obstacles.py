"""Native integration (not the stand-alone semantic decision fixtures)."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ObstacleEdition(unittest.TestCase):
    def test_native_obstacles(self):
        with tempfile.TemporaryDirectory() as work:
            build = '''
import json, sys
from strength.adventure.obstacle_edition import build, default_picks, REVIEWED
from strength.adventure.live_pilot import sha
from strength.adventure.party_edition import read_ref
w,c=default_picks()
out=build(sys.argv[1],[w,c,'Cleric:20:0:0:0:0'])
p=json.loads((out/'obstacle.json').read_bytes())
native=out.parent/p['native']
assert all(d.name==sha((d/'manifest.json').read_bytes()) for d in [out,native])
selections=json.loads((native/'packet.json').read_bytes())['selections']
assert 'Passwall' not in selections[w]['access']['representedSpellbook']
assert any(g['resource']=='Passwall' and 'grand' in selections[p['picks'][2]]['rules'][g['id']]['families'] for g in selections[p['picks'][2]]['direct'])
for n,p in p['prints'].items():
    assert p['row']==read_ref(p['ref']) and p['rowSha256']==REVIEWED[n]
print(out)
'''
            result = subprocess.run([sys.executable, '-c', build, work], cwd=ROOT, check=True,
                                    env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1'}, capture_output=True, text=True)
            out = result.stdout.strip().splitlines()[-1]
            subprocess.run(['node', '--test', 'tests/adventure_obstacles.mjs'], cwd=ROOT, check=True,
                           env={**os.environ, 'OBSTACLE_EDITION': out})
