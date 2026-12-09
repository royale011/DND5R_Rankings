"""Exercise a real source party, without rewriting producer choices."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SubclassParty(unittest.TestCase):
    def test_real_source_selection_and_transactions(self):
        driver = '''
import copy
import json
from pathlib import Path
import sys
from strength.adventure import inputs, source_access
from strength.adventure.party_edition import build, join, qualify, feature_rows
from strength.adventure.native_edition import source_rows
from strength.adventure.subclass_casting import SUBJECTS

work = Path(sys.argv[1])
picks = [f'{s}:{level}:0:0:0:0' for s in SUBJECTS for level in (2, 3, 5, 11, 20)]
other = 'Rogue/Arcane Trickster/XPHB:5:1:1:1:0'
picks += [other, 'Fighter:5:0:0:0:0', 'Wizard:5:0:0:0:0']
out = build(work, picks)
packet = json.loads((out/'packet.json').read_text())
for pick in picks[:-2]:
    s = packet['selections'][pick]
    assert s['accessSha256'] == source_access.stamp(s['access'])
    assert s['access']['profile_sha256'] == source_access.stamp(s['profile'])
    assert s['subclass']['active'] == (s['level'] >= 3)
    assert s['subclass']['subjectRef']['pointer'].startswith('/subclass/')
    assert s['subclass']['baseRef']['pointer'].startswith('/class/')
identity = other.split(':')[0]
a = source_access.build(identity, 5, window=1, stock=1)
i = inputs.produce(identity, 5, window=1, stock=1)
s = join(other, i, a)
selected = packet['selections'][other]
assert s['familyWeight'] == selected['familyWeight'] == i['profiles'][1]['weight']
assert s['inputSha256'] == selected['inputSha256'] == source_access.stamp(i)
assert s['projectionSha256'] == selected['projectionSha256'] == source_access.stamp(a)
assert (s['window'], s['stock'], s['family'], s['alternative'], s['variant']) == (1, 1, 1, 0, 'same')

def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('accepted wrong subject, ancestry or source input')

for wrong in ('Evoker', 'Life Domain', 'Fiend Patron', 'Arcane Trickster', 'Rogue/Arcane Trickster/PHB',
              'Wizard/Theurgy/UA', 'Wizard/Illusionist/XPHB', 'Wizard/Anything/Private'):
    reject(lambda: build(work, [wrong+':3:0:0:0:0']))
for field, value in [('window', 0), ('stock', 0), ('variant', 'related'), ('input_sha256', 'not the input')]:
    reject(lambda: join(other, i, {**a, field:value}))
for ref in ('subjectRef', 'classRef'):
    wrong = copy.deepcopy(a)
    alt = wrong['profiles'][1]['alternatives'][0]
    alt[ref] = alt['classRef' if ref == 'subjectRef' else 'subjectRef']
    reject(lambda: join(other, i, wrong))
wrong = copy.deepcopy(a)
wrong['profiles'][1]['alternatives'][0]['mapping'] = {'adopted': True}
reject(lambda: join(other, i, wrong))
# Matching subject and class hashes are insufficient to bind a foreign printing.
wrong = copy.deepcopy(a)
alt = wrong['profiles'][1]['alternatives'][0]
alt['prints']['Mage Hand']['sourceRef'] = alt['prints']['Disguise Self']['sourceRef']
s = join(other, i, wrong)
qualify(s, list(source_rows('5etools-src/data/spells/spells-xphb.json', 'spell', lambda r: True)), list(feature_rows('Rogue')), i['world'])
assert 'Mage Hand' not in s['transactionAccess']['classCantrips']
assert all(g['resource'] != 'Mage Hand' for g in s['transactionAccess']['planner']['grants'])
(work/'run.json').write_text(json.dumps([str(out), *picks]))
'''
        with tempfile.TemporaryDirectory() as work:
            subprocess.run([sys.executable, '-B', '-c', driver, work], cwd=ROOT, check=True,
                           env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER':'1'})
            subprocess.run(['node', 'tests/adventure_subclass_party.mjs', str(Path(work)/'run.json')], cwd=ROOT, check=True)
