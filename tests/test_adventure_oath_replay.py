"""Replay real public cold selections and audit their immutable lineage."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure import oath_replay as oath
from strength.adventure.field_edition import verify
from strength.adventure.live_pilot import tree

ROOT = Path(__file__).resolve().parents[1]


class OathReplay(unittest.TestCase):
    def test_child_native_payments_and_original_inputs(self):
        extra = (oath.DEFAULT[0].replace(':5:', ':2:'), oath.DEFAULT[3].replace(':5:', ':17:'),
                 'Cleric:5:0:0:0:0', 'Wizard:5:0:0:0:0')
        with tempfile.TemporaryDirectory() as work:
            for name in ('Devotion', 'Paladin/Oath of Conquest/XPHB', 'Paladin/Oath of Devotion/PHB'):
                with self.assertRaises(ValueError):
                    oath.build(work, [name+':5:0:0:0:0'])
            child = oath.build(work, (*oath.DEFAULT, *extra))
            packet = json.loads((child/'packet.json').read_bytes())
            parent = Path(work)/packet['oathReplay']['parent']
            verify(parent)
            verify(child)
            before = tree(parent)
            original = json.loads((parent/'packet.json').read_bytes())
            for pick, sel in original['selections'].items():
                self.assertEqual(packet['selections'][pick], sel)
            for p in before.keys() - {'manifest.json', 'packet.json', 'adventure/native_payments.mjs', 'adventure/preparation.mjs'}:
                self.assertEqual(tree(child)[p], before[p], p)
            subprocess.run(['node', '--v8-pool-size=1', 'tests/adventure_oath_replay.mjs', str(child)], cwd=ROOT, check=True)
            subprocess.run([sys.executable, '-B', '-c', JOIN, str(child)], cwd=ROOT, check=True,
                           env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1'})
            self.assertEqual(tree(parent), before)
            verify(child)


JOIN = '''
import copy, json, sys
from pathlib import Path
from strength.adventure import inputs, oath_replay as o, source_access as sa
packet = json.loads((Path(sys.argv[1])/'packet.json').read_bytes())
idx = {r['ref']['name']: r for r in packet['index']['spells']}
for pick in o.DEFAULT[:4]:
    s = packet['selections'][pick]
    identity = s['identity']
    i, a = inputs.produce(identity, 5), sa.build(identity, 5)
    raw = i['profiles'][0]['alternatives'][0]
    joined, _ = o.qualify(pick, i, a, idx)
    assert json.loads(o.packed(joined)) == s
    assert s['inputSha256'] == sa.stamp(i) and s['projectionSha256'] == sa.stamp(a)
    assert s['access']['profile_sha256'] == sa.stamp(raw)
    for witness in s['subclassGrantEvidence'].values():
        if 'uidRef' in witness:
            assert o.read(witness['uidRef']) == witness['uid']
            assert '|XPHB}' in o.read(witness['textRef'])
            assert o.read(witness['castingRef'])['name'] == 'Spellcasting'

def reject(input_, projection):
    try:
        o.qualify(pick, input_, projection, idx)
    except ValueError:
        return
    raise AssertionError('accepted a foreign cold join')

pick = o.DEFAULT[0]
identity = packet['selections'][pick]['identity']
i, a = inputs.produce(identity, 5), sa.build(identity, 5)
reject(i, dict(a, input_sha256='0'*64))
for field, value in [('publication', 'Other'), ('named', 'Other'), ('short', 'Glory')]:
    inp, projection = copy.deepcopy((i, a))
    profile = inp['profiles'][0]['alternatives'][0]
    profile[field] = value
    projection['input_sha256'] = sa.stamp(inp)
    projection['profiles'][0]['alternatives'][0]['profile_sha256'] = sa.stamp(profile)
    reject(inp, projection)
for field in ('classRef', 'subjectRef'):
    foreign = copy.deepcopy(a)
    foreign['profiles'][0]['alternatives'][0][field]['pointer'] = '/subclass/19'
    reject(i, foreign)
broken = copy.deepcopy(a)
alt = broken['profiles'][0]['alternatives'][0]
alt['prints']['Aid']['sourceRef'] = alt['prints']['Zone of Truth']['sourceRef']
s, _ = o.qualify(pick, i, broken, idx)
assert 'Aid' not in s['transactionAccess']['planner']['alwaysPrepared']
assert not any(g['resource'] == 'Aid' for g in s['transactionAccess']['planner']['grants'])
assert any(g['resource'] == 'Aid' and g['evidence']['uid'] == 'aid|xphb' for g in s['bindingGaps'])
'''
