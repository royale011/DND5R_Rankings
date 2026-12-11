"""Actual source Party/IO/Session and ordinary arrow ready-stock transactions."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from strength.adventure import ammunition,party_edition
from strength.adventure.live_pilot import ROOT,tree


class AmmunitionQuantity(unittest.TestCase):
    def test_pinned_source_and_cold_actual_inventory_payments(self):
        self.assertEqual(len(ammunition.evidence()['rules']),5)
        with tempfile.TemporaryDirectory() as work:
            base=party_edition.build(Path(work)/'base',[
                'Rogue:1:0:0:0:0','Warlock:1:0:0:0:0','Wizard:1:0:0:0:0'],
                cantrip_choices={'Warlock:1:0:0:0:0':['Eldritch Blast|XPHB','Minor Illusion|XPHB'],
                    'Wizard:1:0:0:0:0':['Light|XPHB','Minor Illusion|XPHB','Mage Hand|XPHB']})
            out=ammunition.install(Path(work)/'derived',base);before=tree(out)
            subprocess.run(['node','tests/adventure_ammunition.mjs',str(out)],cwd=ROOT,check=True,timeout=120)
            self.assertEqual(tree(out),before)


if __name__=='__main__':unittest.main()
