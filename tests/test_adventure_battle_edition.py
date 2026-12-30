"""Run the parity probe against imports from two separately materialized trees."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def test_materialized_battle_steps():
    from strength.adventure.battle_edition import ROOT
    from strength.adventure.live_pilot import tree, encode, sha
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        picks = ['Cleric:5:0:0:0:0', 'Fighter:5:0:0:0:0', 'Wizard:5:0:0:0:0']
        cmd = [sys.executable, '-m', 'strength.adventure.battle_edition', '--work', tmp]
        for p in picks:
            cmd.extend(['--pick', p])
        env = dict(os.environ, DND5R_SOURCE_ONLY_ROSTER='1')
        subprocess.run(cmd, cwd=ROOT, env=env, check=True)
        [edition] = [p.parent for p in work.glob('*/packet.json') if 'originalCombat' in json.loads(p.read_bytes())]
        packet = json.loads((edition/'packet.json').read_bytes())
        parent = work/packet['paymentEdition']
        # The parent has the actual original synchronous battle; neither it nor
        # the underlying frozen distribution is generated from a JS test fixture.
        baseline = tree(parent)
        for d in [edition,parent]:
            manifest = (d/'manifest.json').read_bytes()
            assert sha(manifest) == d.name
            assert {k:v for k,v in tree(d).items() if k!='manifest.json'} == json.loads(manifest)
        assert sha((parent/packet['combatPath']).read_bytes()) == packet['originalCombat']
        subprocess.run(['node', str(ROOT/'tests/adventure_native_battle_probe.mjs'), str(parent), str(edition)],
                       env=env, cwd=ROOT, check=True)
        assert encode(tree(parent)) == encode(baseline)

class NativeBattleTests(unittest.TestCase):
    def test_native_parity_and_clock(self):
        test_materialized_battle_steps()

if __name__=="__main__":unittest.main()
