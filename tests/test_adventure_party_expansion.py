"""Cold source and native Node checks for the separately addressed expansion."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure import inputs, matched_party_rules, party_edition, party_expansion as expansion, source_access
from strength.adventure.field_edition import verify
from strength.adventure.live_pilot import ROOT, tree

MASTER = 'Fighter/Battle Master/XPHB'
SOULKNIFE = 'Rogue/Soulknife/XPHB'
BERSERKER = 'Barbarian/Path of the Berserker/XPHB'
CONTROLS = ('Fighter', 'Rogue')


def node(script, *args):
    return subprocess.check_output(['node', '--v8-pool-size=1', str(script), *map(str, args)], cwd=ROOT,
                                   env={**os.environ, 'UV_THREADPOOL_SIZE': '1'}, timeout=45, text=True)


class PartyExpansion(unittest.TestCase):
    def test_registration_refuses_unreviewed_picks(self):
        old, additional = matched_party_rules.subjects(), expansion.subjects()
        self.assertEqual((len(old), len(additional)), (29, 10))
        self.assertFalse(set(old) & set(additional))
        with tempfile.TemporaryDirectory() as tmp:
            for pick in ('Fighter/Eldritch Knight/XPHB:7:0:0:0:0', 'Fighter/Battle Master/PHB:7:0:0:0:0',
                         MASTER+':5:0:0:0:0', MASTER+':7:0:4:0:0', MASTER+':7:0:0:-1:0', 'Fighter:7:0:0:0:0'):
                with self.subTest(pick=pick), self.assertRaises(ValueError):
                    expansion.build(tmp, [pick])
            self.assertEqual(list(Path(tmp).iterdir()), [])
            old_cmd = [sys.executable, '-B', '-m', 'strength.adventure.party_edition',
                       '--work', tmp, '--pick', MASTER+':7:0:0:0:0', '--subclass-registry']
            refused = subprocess.run(old_cmd, cwd=ROOT, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn('unreviewed subject', refused.stderr)
            with self.assertRaisesRegex(ValueError, 'build refused'):
                expansion.build(tmp, [MASTER+':7:0:0:99:0'])
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_all_levels_in_installed_open_party(self):
        case = BERSERKER+':7:1:0:1:0'
        before = dict(os.environ)
        with tempfile.TemporaryDirectory() as tmp:
            for lv in expansion.LEVELS:
                with self.subTest(level=lv):
                    picks = [f'{n}:{lv}:0:0:0:0' for n in (*expansion.subjects(), *CONTROLS)]
                    if lv == 7:
                        picks.append(case)
                    out = expansion.build(tmp, picks)
                    packet = json.loads((out/'packet.json').read_bytes())
                    self.assertEqual(list(packet['selections']), picks)
                    self.assertEqual(packet['edition'], expansion.EDITION)
                    self.assertEqual(packet['legacyTree'], matched_party_rules.LEGACY_TREE)
                    self.assertEqual(dict(os.environ), before)
                    for n in expansion.subjects():
                        sel = packet['selections'][f'{n}:{lv}:0:0:0:0']
                        self.assertEqual(source_access.stamp(sel['profile']), sel['access']['profile_sha256'])
                        self.assertEqual(source_access.stamp(sel['access']), sel['accessSha256'])
                        sub = sel['subclass']
                        row = party_edition.read_ref(sub['subjectRef'])
                        self.assertEqual((row['className'], row['name'], row['source']), tuple(n.split('/')))
                        self.assertTrue(sub['features'])
                        self.assertTrue(all(3 <= f['level'] <= lv and party_edition.read_ref(f['ref'])['level'] == f['level']
                                            for f in sub['features']))
                    node(ROOT/'tests/adventure_party_expansion.mjs', out)
                    verify(out)
                    if lv == 7:
                        sel = packet['selections'][case]
                        cold = inputs.produce(BERSERKER, 7, window=1)
                        raw = cold['profiles'][1]['alternatives'][0]
                        self.assertEqual((sel['window'], sel['stock'], sel['family'], sel['alternative']), (1, 0, 1, 0))
                        self.assertEqual(sel['inputSha256'], source_access.stamp(cold))
                        self.assertEqual(sel['profile'], json.loads(json.dumps(raw)))
                        self.assertEqual(sel['familyWeight'], cold['profiles'][1]['weight'])
                        self.assertEqual(dict(os.environ), before)

    def test_combined_courier_receipts_and_intact_old_edition(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_cmd = [sys.executable, '-B', '-m', 'strength.adventure.party_edition', '--work', tmp, '--subclass-registry']
            for n in ('Bard', *CONTROLS):
                old_cmd.extend(['--pick', n+':7:0:0:0:0'])
            old = Path(subprocess.check_output(old_cmd, cwd=ROOT, timeout=60, text=True,
                       env={**os.environ, 'PYTHONHASHSEED': '0', 'DND5R_SOURCE_ONLY_ROSTER': '1'}).strip())
            old_tree = tree(old)
            sibling, recipe = expansion.build_courier(tmp, 7, [MASTER, SOULKNIFE, 'Bard'])
            combined = Path(tmp)/recipe['parent']
            self.assertNotIn(combined.name, (old.name, sibling.name))
            self.assertFalse(recipe['rankEligible'])
            self.assertEqual(recipe['support'], {'keeper': 'Fighter', 'receiver': 'Rogue'})
            old_packet, new_packet = (json.loads((p/'packet.json').read_bytes()) for p in (old, combined))
            self.assertEqual((old_packet['edition'], new_packet['edition']), (party_edition.EDITION, expansion.EDITION))
            for pick, sel in old_packet['selections'].items():
                self.assertEqual(new_packet['selections'][pick], sel)
            for name in ('native.mjs', 'native_payments.mjs', 'martial_resources.mjs', 'session_core.mjs'):
                self.assertEqual((old/'adventure'/name).read_bytes(), (combined/'adventure'/name).read_bytes())
            replay = sibling/'matched_party.mjs'
            for name in (MASTER, SOULKNIFE):
                first, second = json.loads(node(replay, name, 55111, 2))
                for trial in (first, second):
                    self.assertEqual(trial['openingSlotRoute'], 'not-prepared')
                    self.assertEqual(trial['slotsAfter'], [])
                    self.assertIsNone(trial['cast'])
                    receipt = trial['paperReceipt']
                    self.assertEqual((receipt['uid'], receipt['before'], receipt['after']), ('Paper|XPHB', 1, 0))
                    self.assertIn(recipe['rules']['Paper']['sourceId'], receipt['sourceRefs'])
                    self.assertEqual(trial['blankSheets'], 0)
                self.assertTrue(first['objective']['value'])
                self.assertEqual(first['trace'][-1]['delivered'], ['packet-a'])
                self.assertEqual((first['original']['holder'], first['original']['at']), ('receiver', 'town'))
                self.assertEqual([e['actor'] for e in first['trace'] if e['action'] in ('release','accept')], ['keeper','receiver'])
                self.assertIs(second['objective']['value'], name == SOULKNIFE)
                self.assertIs(second['check']['total'] >= second['check']['dc'], name == SOULKNIFE)
            bard, = json.loads(node(replay, 'Bard', 55111, 1))
            paid, = [e for e in bard['trace'] if e['event'] == 'payment']
            self.assertTrue(paid['paid'])
            self.assertEqual(paid['slotBefore'][0]-1, paid['slotAfter'][0])
            self.assertEqual(paid['printRef']['sourceId'], recipe['rules']['Comprehend Languages']['sourceId'])
            self.assertTrue(bard['objective']['value'])
            self.assertIsNone(bard['paperReceipt'])
            self.assertEqual(tree(old), old_tree)
            for path in (old, combined, sibling):
                verify(path)
