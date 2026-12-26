"""Build and exercise the exact addressed native relocation entry offline."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure.live_pilot import encode, sha
from strength.adventure.party_edition import read_ref
from strength.adventure.relocation_edition import BOOK_CHOICES, CLERIC_PICK, RULES, WIZARD, build, wizard_choices

ROOT = Path(__file__).resolve().parents[1]
NO_BOOK = 'Wizard:17:1:0:0:0'
GRAND = 'Cleric:20:0:0:0:0'
LOW_HP = 'Cleric:1:0:0:0:0'


class RelocationEdition(unittest.TestCase):
    def test_addressed_native_trajectories(self):
        no_book = list(BOOK_CHOICES)
        no_book[6] = ('Banishment', 'Arcane Eye')
        no_book[12] = ('Reverse Gravity', 'Forcecage')
        no_book[16] = ('Time Stop', 'Foresight')
        with tempfile.TemporaryDirectory() as work:
            out = build(work, [WIZARD, CLERIC_PICK, NO_BOOK, GRAND, LOW_HP], growth_choices={
                WIZARD: wizard_choices(), NO_BOOK: wizard_choices(no_book),
            })
            data = json.loads((out/'relocation.json').read_bytes())
            self.assertFalse(data['rankEligible'])
            native = out.parent/data['native']
            for directory in (out, native):
                manifest = (directory/'manifest.json').read_bytes()
                self.assertEqual(directory.name, sha(manifest))
                for name, digest in json.loads(manifest).items():
                    self.assertEqual(digest, sha((directory/name).read_bytes()))
            for _, _, name, row_hash in RULES:
                proof = data['rules'][name]
                self.assertEqual(read_ref(proof['ref']), proof['row'])
                self.assertEqual(sha(encode(proof['row'])), proof['rowSha256'])
                self.assertEqual(row_hash, proof['rowSha256'])
            selections = json.loads((native/'packet.json').read_bytes())['selections']
            journal = selections[WIZARD]['sourcePacket']['journal']
            self.assertIn('Dimension Door|XPHB', [s['uid'] for s in journal[6]['spells']])
            self.assertIn('Teleport|XPHB', [s['uid'] for s in journal[12]['spells']])
            self.assertIn('Wish|XPHB', [s['uid'] for s in journal[16]['spells']])
            self.assertTrue({'Wish', 'Dimension Door', 'Teleport'}.isdisjoint(selections[NO_BOOK]['access']['representedSpellbook']))
            subprocess.run(['node', '--test', 'tests/adventure_relocation.mjs'], cwd=ROOT, check=True,
                           env={**os.environ, 'RELOCATION_EDITION': str(out)})


if __name__ == '__main__':
    unittest.main()
