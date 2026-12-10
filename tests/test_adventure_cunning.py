"""Actual source pools, real elapsed recovery, use history and rest identity."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from strength.adventure import cunning_edition, party_battle_edition
from strength.adventure.live_pilot import ROOT, tree


class CunningRecovery(unittest.TestCase):
    def test_actual_source_episode_and_native_lifetime(self):
        with tempfile.TemporaryDirectory() as work:
            out=cunning_edition.build(work)
            before=tree(out)
            packet=json.loads((out/'packet.json').read_bytes())
            self.assertNotIn('warlockCunning',packet['selections']['Warlock:1:0:0:0:0'])
            for level,cap in [(2,1),(10,1),(11,2),(16,2),(17,2),(19,2),(20,4)]:
                rule=packet['selections'][f'Warlock:{level}:0:0:0:0']['warlockCunning']
                self.assertEqual(rule['recoveryMaximum'],cap)
                self.assertEqual(rule['featureRef']['pointer'],'/classFeature/21')
                self.assertEqual(rule['masterRef'] is not None,level==20)
            subprocess.run(['node','tests/adventure_cunning.mjs',str(out)],cwd=ROOT,check=True,timeout=120)
            self.assertEqual(tree(out),before)

    def test_shared_party_discovers_the_same_source_rite(self):
        with tempfile.TemporaryDirectory() as work:
            out=party_battle_edition.build(work,[f'{cls}:11:0:0:0:0' for cls in party_battle_edition.BASE])
            before=tree(out)
            subprocess.run(['node','tests/adventure_cunning_battle.mjs',str(out)],cwd=ROOT,check=True,timeout=60)
            self.assertEqual(tree(out),before)


if __name__=='__main__':unittest.main()
