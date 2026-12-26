"""3E native source campaign route, on a single addressed party and Session."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Ritual(unittest.TestCase):
    def test_source_party_npc_main_actions_and_card_route(self):
        with tempfile.TemporaryDirectory() as work:
            out = subprocess.check_output([sys.executable, '-m', 'strength.adventure.ritual_edition', '--work', work],
                text=True, cwd=ROOT, env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1'}, timeout=90)
            subprocess.run(['node', 'tests/adventure_ritual.mjs', out.strip().splitlines()[-1]],
                           cwd=ROOT, check=True, timeout=90)
            for level in (11,12,13,15,16):
                cmd=[sys.executable,'-m','strength.adventure.ritual_edition','--work',work]
                for cls in ('Wizard','Cleric','Warlock','Rogue'):
                    cmd+=['--pick',f'{cls}:{level}:0:0:0:0']
                built=subprocess.check_output(cmd,text=True,cwd=ROOT,
                    env={**os.environ,'DND5R_SOURCE_ONLY_ROSTER':'1'},timeout=90)
                subprocess.run(['node','tests/adventure_ritual.mjs',built.strip().splitlines()[-1],str(level)],
                               cwd=ROOT,check=True,timeout=90)



if __name__ == '__main__':
    unittest.main()
