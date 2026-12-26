"""Real Actor/IO custody loss and actor-specific fixed ordinary armor history."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from strength.adventure import party_edition,party_battle_edition,custody_events
from strength.adventure.live_pilot import ROOT,tree


class CustodyEvents(unittest.TestCase):
    def test_pinned_source_and_actual_cold_custody(self):
        self.assertEqual(len(custody_events.evidence()['rules']),8)
        with tempfile.TemporaryDirectory() as work:
            base=party_edition.build(Path(work)/'base',['Warlock:1:0:0:0:0','Wizard:1:0:0:0:0'],
                cantrip_choices={'Warlock:1:0:0:0:0':['Eldritch Blast|XPHB','Minor Illusion|XPHB']})
            out=custody_events.install(Path(work)/'derived',base);before=tree(out)
            subprocess.run(['node','tests/adventure_custody_events.mjs',str(out)],cwd=ROOT,check=True,timeout=120)
            self.assertEqual(tree(out),before)

    def test_actual_mage_armor_survives_other_actor_inventory_changes(self):
        with tempfile.TemporaryDirectory() as work:
            picks=[f'{cls}:1:0:0:0:0' for cls in party_battle_edition.BASE]
            base=party_battle_edition.build(Path(work)/'base',picks,
                cantrip_choices={'Warlock:1:0:0:0:0':['Eldritch Blast|XPHB','Minor Illusion|XPHB']})
            out=custody_events.install(Path(work)/'derived',base);before=tree(out)
            subprocess.run(['node','tests/adventure_custody_armor.mjs',str(out)],cwd=ROOT,check=True,timeout=120)
            self.assertEqual(tree(out),before)


if __name__=='__main__':unittest.main()
