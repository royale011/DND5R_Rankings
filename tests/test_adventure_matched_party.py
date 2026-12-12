"""Small real cohort: two base picks, one extension; same two support picks."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure.matched_party_rules import subjects

ROOT = Path(__file__).resolve().parents[1]


class MatchedCourier(unittest.TestCase):
    def test_real_matched_day(self):
        with tempfile.TemporaryDirectory() as tmp:
            picks = ('Bard', 'Fighter', 'Warlock/Archfey Patron/XPHB')
            cmd = [sys.executable, '-B', '-m', 'strength.adventure.matched_party', '--work', tmp,
                   '--count', '2', '--seed', '55111']
            for pick in picks:
                cmd.extend(['--subject', pick])
            report = json.loads(subprocess.check_output(cmd, cwd=ROOT, timeout=100))
            self.assertTrue(report['completeRequested'])
            self.assertFalse(report['rankEligible'])
            self.assertEqual(len(report['registered']), 29)
            self.assertEqual(report['registered'], subjects())
            self.assertEqual([r['identity'] for r in report['rows']], list(picks))
            [(address, recipe)] = report['editions'].items()
            self.assertEqual(recipe['project']['cell'], [16, 0, 1, '将原本人签的凭证交回聚落'])
            for pick in (*picks, 'Rogue'):
                sel = recipe['selections'][pick]
                self.assertEqual(sel['pick'], pick+':7:0:0:0:0')
                ref = sel['subjectRef']
                raw = (ROOT/ref['path']).read_bytes()
                self.assertEqual(hashlib.sha256(raw).hexdigest(), ref['sha256'])
                _, section, number = ref['pointer'].split('/')
                actual = json.loads(raw)[section][int(number)]
                self.assertEqual(actual['name'], pick.split('/')[-2] if '/' in pick else pick)
                self.assertEqual(actual['source'], 'XPHB')
            bard, fighter, patron = [r['trials'] for r in report['rows']]
            for t, rank in [(bard[0], 1), (patron[0], 4)]:
                pay, = [e for e in t['trace'] if e['event']=='payment']
                self.assertEqual((pay['rank'], pay['paid'], pay['at']), (rank, True, 0))
                self.assertEqual(pay['slotAfter'], t['slotsAfter'])
                self.assertEqual(t['slotsBefore'][rank-1]-1, t['slotsAfter'][rank-1])
                self.assertEqual(t['materialRemaining'], 1)
                self.assertEqual(t['blankSheets'], 1)
                self.assertEqual(t['knowledge']['focal'][0]['at'], 66)
                self.assertEqual(t['trace'][-1]['delivered'], ['packet-a'])
                self.assertEqual(t['original']['holder'], 'receiver')
            for t, passed in zip(fighter, (True, False)):
                self.assertIs(t['objective']['value'], passed)
                self.assertIs(t['check']['total']>=t['check']['dc'], passed)
                self.assertIsNone(t['cast'])
                self.assertEqual(t['paperReceipt']['after'], 0)
                self.assertEqual(t['blankSheets'], 0)
            self.assertEqual(fighter[1]['original']['holder'], 'keeper')
            out = Path(tmp)/address
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_matched_party.mjs', str(out)],
                           check=True, cwd=ROOT, timeout=30)
            for bundle in (out, Path(tmp)/recipe['parent']):
                manifest = (bundle/'manifest.json').read_bytes()
                self.assertEqual(hashlib.sha256(manifest).hexdigest(), bundle.name)
                for p, h in json.loads(manifest).items():
                    self.assertEqual(hashlib.sha256((bundle/p).read_bytes()).hexdigest(), h)

    def test_unregistered_never_becomes_a_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = subprocess.run([sys.executable, '-B', '-m', 'strength.adventure.matched_party', '--work', tmp,
                                '--subject', 'Archfey Patron'], cwd=ROOT, capture_output=True, timeout=15)
            self.assertEqual(p.returncode, 1)
            row, = json.loads(p.stdout)['rows']
            self.assertEqual((row['stage'], row['status']), ('select', 'unsupported'))
            self.assertEqual(list(Path(tmp).iterdir()), [])
