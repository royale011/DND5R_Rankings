"""Real cold source selections, in a producer process isolated from other tests."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PartyEdition(unittest.TestCase):
    def test_mixed_source_party(self):
        with tempfile.TemporaryDirectory() as work:
            driver = '''
from strength.adventure.party_edition import build, join
from strength.adventure import inputs, source_access
from strength.adventure.live_pilot import encode, sha, tree, materialize
from strength.function.cold_context import Cold
import json, sys
from pathlib import Path
work=Path(sys.argv[1]); picks=[]; adept=False
for cls in ('Wizard','Warlock','Cleric'):
    a=source_access.build(cls,17)
    inp=inputs.produce(cls,17)
    choices=[(i,j,p) for i,r in enumerate(a['profiles']) for j,p in enumerate(r['alternatives']) if p['planner']]
    def score(choice):
        p=choice[2];bases=p['grantBasis'].values()
        return ('evocation-adept-always' in bases, 'wizard-ritual' in bases, 'paid-selection' in bases, len(p['planner']['grants']))
    i,j,p=max(choices,key=score);adept|='evocation-adept-always' in p['grantBasis'].values()
    pick=f'{cls}:17:0:0:{i}:{j}';picks.append(pick)
    for wrong in ({'input_sha256':'0'*64},{'window':1},{'stock':1},{'identity':'Other'}):
        try: join(pick,inp,{**a,**wrong})
        except ValueError: pass
        else: raise AssertionError(wrong)
assert adept, 'fixture must exercise the actual AU feat'
out=build(work,picks);packet=json.loads((out/'packet.json').read_text())
with Cold(work/'compare-cold') as cold: materialize(cold,work/'compare-legacy')
legacy=tree(work/'compare-legacy');assert sha(encode(legacy))==packet['legacyTree']
assert all(tree(out)[p]==h for p,h in legacy.items() if p!=packet['nativePath'] and not p.endswith('function-engine.json'))
(work/'run.json').write_text(json.dumps([str(out),*picks]))
'''
            subprocess.run([sys.executable, '-c', driver, work], cwd=ROOT, check=True,
                           env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER':'1'})
            subprocess.run(['node', 'tests/adventure_party_source.mjs', str(Path(work)/'run.json')], cwd=ROOT, check=True)
