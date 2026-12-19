"""Physical inventory identity and objective receipts on actual source Actors."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from strength.adventure import party_edition
from strength.adventure.live_pilot import ROOT, tree


class ExternalInventoryEvidence(unittest.TestCase):
    def test_unique_stock_identity_and_actual_handoff_to_goal(self):
        with tempfile.TemporaryDirectory() as work:
            out=party_edition.build(work,['Wizard:1:0:0:0:0','Rogue:1:0:0:0:0'])
            before=tree(out)
            subprocess.run(['node','tests/adventure_inventory_evidence.mjs',str(out)],cwd=ROOT,check=True,timeout=60)
            self.assertEqual(tree(out),before)


if __name__=='__main__':unittest.main()
