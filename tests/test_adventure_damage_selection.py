"""Cold 3E/source-party default-damage observation boundary with real IO."""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest

from strength.adventure import damage_selection, ritual_edition
from strength.adventure.live_pilot import ROOT, sha, tree


class DamageSelection(unittest.TestCase):
    def test_actual_source_observation_and_payment(self):
        with tempfile.TemporaryDirectory() as work:
            out = ritual_edition.build(work)
            packet = json.loads((out/'packet.json').read_bytes())
            binding = json.loads((out/'adventure/ritual-binding.json').read_bytes())
            parent = out.parent/binding['base']
            proof = json.loads((parent/packet['damageSelection']).read_bytes())
            self.assertEqual(packet['damageSelection'], damage_selection.EVIDENCE)
            self.assertEqual(proof['producerSha256'], sha(Path(damage_selection.__file__).read_bytes()))
            self.assertEqual(proof['installedCombat']['sha256'], sha((parent/proof['installedCombat']['path']).read_bytes()))
            horizon = json.loads((parent/packet['combatHorizon']).read_bytes())
            for row in horizon['installedFiles'].values():
                self.assertEqual(row['sha256'], sha((parent/row['path']).read_bytes()))
            frozen = tree(parent)
            subprocess.run(['node','tests/adventure_damage_selection.mjs',str(out)],cwd=ROOT,check=True,timeout=90)
            self.assertEqual(tree(parent), frozen)
            for directory in (out,parent):
                manifest=(directory/'manifest.json').read_bytes()
                self.assertEqual(directory.name,sha(manifest))
                self.assertEqual(tree(directory),{**json.loads(manifest),'manifest.json':directory.name})
