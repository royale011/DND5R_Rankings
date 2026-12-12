"""Materialize the actual source alternatives, then transact on native Actors."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BaseMartialTransactions(unittest.TestCase):
    def test_source_selected_parties_and_resources(self):
        with tempfile.TemporaryDirectory() as work:
            driver = '''
from copy import deepcopy
import json, sys
from pathlib import Path
from strength.adventure import inputs, source_access
from strength.adventure.party_edition import MARTIAL, build, join, qualify, feature_rows, read_ref
from strength.adventure.live_pilot import encode

work=Path(sys.argv[1]); picks=[]; expected={}
for lv in (1, 5, 11, 20):
    for cls in (*MARTIAL, 'Rogue'):
        # Non-default stock and minority family, without inventing replacements.
        w,s,f=(2,3,1) if (cls,lv)==('Barbarian',11) else (0,0,0)
        pick=f'{cls}:{lv}:{w}:{s}:{f}:0'; picks.append(pick)
        inp=inputs.produce(cls,lv,window=w,stock=s)
        row=inp['profiles'][f]
        expected[pick]=(row['weight'],row['alternatives'][0])

def rejected(fn, message):
    try:
        fn()
    except ValueError as e:
        assert message in str(e), str(e)
    else:
        raise AssertionError(message)

pick='Fighter:5:0:0:0:0'
inp,projection=inputs.produce('Fighter',5),source_access.build('Fighter',5)
wrong=deepcopy(projection); wrong['profiles'][0]['alternatives'][0]['planner']=None
rejected(lambda:join(pick,inp,wrong),'unreviewed class')
wrong=deepcopy(projection); wrong['profiles'][0]['alternatives'][0]['classRef']['sha256']='0'*64
s=join(pick,inp,wrong)
rejected(lambda:qualify(s,[],list(feature_rows('Fighter')),inp['world']),'source changed')

out=build(work,picks); packet=json.loads((out/'packet.json').read_text()); expected=json.loads(encode(expected))
for pick,(weight,p) in expected.items():
    sel=packet['selections'][pick]
    assert sel['familyWeight']==weight and sel['profile']==p
    assert sel['access']['planner'] is not None and not sel['access']['planner']['grants']
    if sel['identity']=='Rogue':
        assert 'martial' not in sel
        continue
    base=read_ref(sel['access']['classRef']); assert (base['name'],base['source'])==(sel['identity'],'XPHB')
    for r in sel['martial']['resources']:
        raw=read_ref(r['featureRef']); assert (raw['source'],raw['className'],raw['level'])==('XPHB',sel['identity'],r['acquiredAt'])
        if r['resource']!='Action Surge': assert int(read_ref(r['capacityRef']))==r['maximum']
        else: assert read_ref(r['capacityRef'])['level']==(17 if sel['level']>=17 else 2)
        for kind,ref in r['recoveryRefs'].items(): assert read_ref(ref)['name']==kind.title()+' Rest'
        if r['resource']=='Second Wind':
            text=' '.join(raw['entries']); assert all(part in text for part in ('Bonus Action|XPHB','1d10','plus your Fighter level','one expended use','all expended uses'))
assert expected['Barbarian:11:2:3:1:0'][0]==0.125 and expected['Barbarian:11:2:3:1:0'][1]['gear']
paid_pick='Fighter:11:0:0:0:0'; paid=build(work,[paid_pick],paid=True)
actual=json.loads((paid/'packet.json').read_text())['selections'][paid_pick]['profile']
assert actual==json.loads(encode(inputs.produce('Fighter',11,paid=True)['profiles'][0]['alternatives'][0]))
assert actual['paidFeat']=='Tactical Combatant'
(work/'run.json').write_text(json.dumps([str(out),picks,str(paid),paid_pick]))
'''
            subprocess.run([sys.executable, '-c', driver, work], cwd=ROOT, check=True,
                           env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER':'1'})
            subprocess.run(['node', 'tests/adventure_base_martials.mjs', str(Path(work)/'run.json')], cwd=ROOT, check=True)
