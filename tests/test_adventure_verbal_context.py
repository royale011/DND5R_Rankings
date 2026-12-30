"""Same-source V/non-V payments under a trusted environmental permission."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from strength.adventure import party_battle_edition
from strength.adventure.live_pilot import ROOT, tree


class VerbalEnvironment(unittest.TestCase):
    def test_actual_shared_source_io_obeys_current_environment(self):
        with tempfile.TemporaryDirectory() as work:
            out=party_battle_edition.build(work,[f'{c}:1:0:0:0:0' for c in party_battle_edition.BASE],
                cantrip_choices={'Wizard:1:0:0:0:0':['Light|XPHB','Minor Illusion|XPHB','Mage Hand|XPHB']})
            before=tree(out)
            subprocess.run(['node','tests/adventure_verbal_context.mjs',str(out)],cwd=ROOT,check=True,timeout=60)
            self.assertEqual(tree(out),before)


if __name__=='__main__':unittest.main()
