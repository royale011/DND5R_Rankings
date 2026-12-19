"""Cold source preparation, book acquisition and original Actor/IO integration."""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest
from strength.adventure import party_edition
from strength.adventure.live_pilot import ROOT, tree


class WizardScribing(unittest.TestCase):
    def test_cold_source_scroll_copying_and_current_book_authority(self):
        picks=['Wizard:5:0:0:0:0','Wizard:1:0:0:0:0']
        cantrips={p:[n+'|XPHB' for n in ['Fire Bolt','Light','Mage Hand','Ray of Frost'][:4 if ':5:' in p else 3]] for p in picks}
        with tempfile.TemporaryDirectory() as work:
            out=party_edition.build(work,picks,cantrip_choices=cantrips)
            packet=json.loads((out/'packet.json').read_bytes())
            for pick in picks:
                sel=packet['selections'][pick];e=sel['wizardScribing']
                self.assertEqual(e['initialBook'],sel['access']['representedSpellbook'])
                self.assertTrue(all(g['acquisition']=='eligible' for g in e['grants']))
                self.assertTrue(all(o['level']<=e['maximum'] for o in e['options']))
                self.assertNotIn('Bless|XPHB',{o['uid'] for o in e['options']})
            before=tree(out)
            subprocess.run(['node','tests/adventure_wizard_scribing.mjs',str(out)],cwd=ROOT,check=True,timeout=90)
            self.assertEqual(tree(out),before)


if __name__=='__main__':unittest.main()
