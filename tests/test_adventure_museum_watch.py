"""Cold regressions for the addressed 1C watch child, using real Node execution."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class MuseumWatchTest(unittest.TestCase):
    def test_cold_child_and_unchanged_ancestor(self):
        def python(module, work):
            return Path(subprocess.check_output(
                [sys.executable, '-B', '-m', module, '--work', work], cwd=ROOT, text=True).strip())

        def node(entry, *args):
            return subprocess.check_output(['node', '--v8-pool-size=1', str(entry), *map(str, args)], cwd=ROOT, text=True)

        with tempfile.TemporaryDirectory() as work:
            parent = python('strength.adventure.museum_edition', work)
            original = {p.name: sha(p.read_bytes()) for p in parent.iterdir()}
            child = python('strength.adventure.museum_watch_edition', work)
            self.assertNotEqual(parent, child)
            self.assertEqual(original, {p.name: sha(p.read_bytes()) for p in parent.iterdir()})
            self.assertEqual(child.name, sha((child / 'manifest.json').read_bytes()))
            for name in ('session.mjs', 'museum_script.mjs', 'objectives.mjs', 'card_contracts.mjs'):
                self.assertEqual(sha((child / name).read_bytes()), original[name])
            card = json.loads((child / 'card.json').read_bytes())
            self.assertEqual(card['watch']['ancestor'], parent.name)
            self.assertEqual(card['watch']['ancestorRuntime'], original['museum.mjs'])
            self.assertEqual(card['native'], json.loads((parent / 'card.json').read_bytes())['native'])
            for entry in card['watch']['rules'].values():
                path, pointer = entry['ref'].split('#')
                raw = (ROOT / path).read_bytes()
                self.assertEqual(entry['documentSha256'], sha(raw))
                row = json.loads(raw)
                for token in pointer[1:].split('/'):
                    row = row[int(token)] if isinstance(row, list) else row[token]
                encoded = json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
                self.assertEqual(entry['sha256'], sha(encoded))
            old = json.loads(node(parent / 'museum.mjs'))
            self.assertTrue(old['diagnostic']['routeCompleted'])
            self.assertEqual(old['recipient']['at'], 'quay')
            entry = child / 'museum_watch_policy.mjs'
            live = json.loads(node(entry, '--seed', 2))
            self.assertEqual(live['recipient']['at'], 'alley')
            self.assertEqual(live['object']['holder'], 'recipient')
            self.assertEqual(live['goals']['value'], 1)
            missed = json.loads(node(entry, '--route', 'missed-escort', '--condition', 'late-contact', '--seed', 2))
            self.assertEqual(missed['at'], 14400)
            self.assertEqual(missed['goals']['value'], .25)
            self.assertFalse(missed['observedHandoff'])
            window = ('--route', 'window', '--seed', 924)
            escaped = json.loads(node(entry, *window))
            self.assertEqual(escaped['goals']['value'], 1)
            self.assertEqual(escaped['object']['at'], 'quill-room')
            caught_up = json.loads(node(entry, *window, '--condition', 'near-watch'))
            self.assertEqual(caught_up['encounter']['status'], 'unsupported-combat-continuation')
            self.assertEqual(caught_up['encounter']['actors'], ['rogue-1'])
            self.assertIsNone(caught_up['goals']['value'])
            self.assertFalse(caught_up['participants'][0]['detained'])
            node(ROOT / 'tests/adventure_museum_watch.mjs', child)
