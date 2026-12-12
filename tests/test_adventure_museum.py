"""Integration tests: actual addressed 1C task, native actors and public rules."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import museum_edition

ROOT = Path(__file__).resolve().parents[1]


class MuseumConsequences(unittest.TestCase):
    def test_native_trajectories(self):
        with tempfile.TemporaryDirectory() as tmp:
            regular = museum_edition.build(tmp)
            novice = museum_edition.build(tmp, ['Rogue:1:0:0:0:0'] * 4)
            binding = json.loads((regular / 'card.json').read_text())
            self.assertNotEqual(regular, novice)
            for ref in binding['sources'].values():
                text = (ROOT / ref['path']).read_bytes()
                if 'pointer' in ref:
                    row = json.loads(text)
                    for k in ref['pointer'].strip('/').split('/'):
                        row = row[int(k)] if isinstance(row, list) else row[k]
                    payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
                    self.assertEqual(hashlib.sha256(payload).hexdigest(), ref['rowSha256'])
                elif 'start' in ref:
                    text = text.replace(b'\r\n', b'\n')
                    text = text[text.index(ref['start'].encode()):text.index(ref['stop'].encode())]
                self.assertEqual(hashlib.sha256(text).hexdigest(), ref['sha256'])
                for interaction in ref.get('interactions', {}).values():
                    row = json.loads((ROOT/ref['path']).read_bytes())
                    for key in interaction['pointer'].strip('/').split('/'):
                        row = row[int(key)] if isinstance(row, list) else row[key]
                    payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
                    self.assertEqual(hashlib.sha256(payload).hexdigest(), interaction['rowSha256'])
            subprocess.run(['node', str(ROOT/'tests/adventure_museum.mjs'), str(regular), str(novice)], cwd=ROOT, check=True)
