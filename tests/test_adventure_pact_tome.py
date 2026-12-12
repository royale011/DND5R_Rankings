"""Cold, real early Warlock selections with independent Tome lifecycle/IO."""
import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import party_edition, party_battle_edition, pact_tome, inputs, source_access, cantrip_choices, native_edition
from strength.adventure.live_pilot import ROOT, sha, tree, materialize, encode
from strength.function.cold_context import Cold

PICKS=[f'Warlock:{level}:0:0:0:0' for level in (1,2)]
CANTRIPS={p:['Eldritch Blast|XPHB','Minor Illusion|XPHB'] for p in PICKS}
FULL={'levels':[
    {'level':1,'gained':[{'invocation':'Pact of the Tome|XPHB'}],'replaced':[]},
    {'level':2,'gained':[{'invocation':'Agonizing Blast|XPHB','cantrip':'Eldritch Blast|XPHB'},
                        {'invocation':'Repelling Blast|XPHB','cantrip':'Eldritch Blast|XPHB'}],'replaced':[]},
]}


def original_selection(pick):
    os.environ['DND5R_SOURCE_ONLY_ROSTER']='1'
    level=int(pick.split(':')[1]);inp=inputs.produce('Warlock',level);projection=source_access.build('Warlock',level)
    original=party_edition.join(pick,inp,projection)
    selected,_=cantrip_choices._derive(pick,original,inp,projection,CANTRIPS[pick])
    return selected,projection['producers']


def verify(directory):
    manifest=(directory/'manifest.json').read_bytes()
    assert directory.name==sha(manifest)
    assert tree(directory)=={**json.loads(manifest),'manifest.json':directory.name}


class PactTome(unittest.TestCase):
    def test_source_records_real_lifetime_and_material_transactions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            partial=party_edition.build(root,PICKS,cantrip_choices=CANTRIPS)
            complete=party_edition.build(root,PICKS,cantrip_choices=CANTRIPS,invocation_choices={PICKS[1]:FULL})
            original_packet=json.loads((partial/'packet.json').read_bytes())
            packet=json.loads((complete/'packet.json').read_bytes())
            with Cold(root/'cold-original') as cold:materialize(cold,root/'original-runtime')
            original_native=(root/'original-runtime'/packet['nativePath']).read_bytes()
            self.assertEqual(sha(original_native),packet['originalNative'])
            self.assertEqual(sha(encode(tree(root/'original-runtime'))),packet['legacyTree'])
            self.assertEqual((complete/packet['nativePath']).read_bytes(),native_edition.isolate(original_native),
                             'Tome adds no generated native Actor source change beyond the existing isolation')
            for pick in PICKS:
                before,_=original_selection(pick);after=packet['selections'][pick];tome=after['tome']
                self.assertEqual(after['profile'],json.loads(party_edition.encode(before['profile'])))
                self.assertEqual(after['access'],json.loads(party_edition.encode(before['access'])))
                self.assertEqual(after['sourceId'],before['sourceId'])
                self.assertEqual(tome['selection']['originalProjectionSha256'],sha(party_edition.encode(before['access'])))
                self.assertEqual(tome['selection']['paidSelections'],before['access']['selectedBuild']['selected'])
                self.assertEqual(tome['selection']['learnedSlots'],before['access']['learnedSlots'])
                self.assertEqual(tome['historicalBookIntent']['unresolvedCantripPositions'],2)
                self.assertEqual(len(tome['originalPactProjection']),2)
                for g in tome['originalPactProjection']:
                    self.assertNotIn(g['id'],after['rules'],'original pact-book projection is not silently rewritten into a paid route')
                for key,rule in tome['rules'].items():
                    ref=rule['ref'];self.assertEqual(sha(party_edition.encode(party_edition.read_ref(ref))),rule['rowSha256'],key)
                self.assertEqual(tome['producerSha256'],sha(Path(pact_tome.__file__).read_bytes()))
                self.assertTrue(all(after['rules'][g['id']]['basis']=='pact-tome' for g in tome['grants']))
            pending=original_packet['selections'][PICKS[1]]['tome']['invocations']
            self.assertEqual((pending['capacity'],pending['unresolvedPositions']),(3,2))
            self.assertIsNone(pending['known'][0]['acquiredAt'])
            self.assertEqual(packet['selections'][PICKS[1]]['tome']['invocations']['record']['kind'],'explicit-new-initial-choices')
            self.assertEqual(packet['selections'][PICKS[1]]['tome']['invocations']['unresolvedPositions'],0)
            self.assertEqual(packet['selections'][PICKS[1]]['access'],original_packet['selections'][PICKS[1]]['access'])
            frozen={path:tree(path) for path in (partial,complete)}
            subprocess.run(['node','tests/adventure_pact_tome.mjs',str(partial),'partial'],cwd=ROOT,check=True,timeout=60)
            subprocess.run(['node','tests/adventure_pact_tome.mjs',str(complete)],cwd=ROOT,check=True,timeout=60)
            for path in frozen:
                verify(path);self.assertEqual(tree(path),frozen[path])

    def test_initial_invocation_choices_are_not_free_or_retroactive(self):
        selected,_=original_selection(PICKS[1]);rule=pact_tome.rules()
        base=party_edition.read_ref(selected['access']['classRef']);table=base['classTableGroups'][0]
        self.assertEqual(len(pact_tome._initial_invocations(FULL,selected,rule,table)),3)
        cases=[]
        illegal=copy.deepcopy(FULL);illegal['levels'][0]['gained']=[{'invocation':'Agonizing Blast|XPHB','cantrip':'Eldritch Blast|XPHB'}];cases.append(illegal)
        illegal=copy.deepcopy(FULL);illegal['levels'][1]['gained'].pop();cases.append(illegal)
        illegal=copy.deepcopy(FULL);illegal['levels'][1]['gained'][1]=illegal['levels'][1]['gained'][0].copy();cases.append(illegal)
        illegal=copy.deepcopy(FULL);illegal['levels'][1]['gained'][1]['cantrip']='Minor Illusion|XPHB';cases.append(illegal)
        illegal=copy.deepcopy(FULL);illegal['levels'][1]['gained'][0]['cantrip']='Fire Bolt|XPHB';cases.append(illegal)
        illegal=copy.deepcopy(FULL);illegal['levels'][1]['replaced']=[{'from':'Pact of the Tome|XPHB','to':'Pact of the Blade|XPHB'}];cases.append(illegal)
        for choice in cases:
            with self.subTest(choice=choice),self.assertRaises(ValueError):pact_tome._initial_invocations(choice,selected,rule,table)
        with tempfile.TemporaryDirectory() as tmp,self.assertRaisesRegex(ValueError,'exact selected picks'):
            party_edition.build(tmp,[PICKS[0]],invocation_choices={PICKS[1]:FULL})

    def test_same_actor_dynamic_book_sources_reach_common_combat_payment(self):
        with tempfile.TemporaryDirectory() as tmp:
            picks=[f'{c}:1:0:0:0:0' for c in party_battle_edition.BASE]
            out=party_battle_edition.build(tmp,picks,cantrip_choices={PICKS[0]:CANTRIPS[PICKS[0]]})
            frozen=tree(out)
            subprocess.run(['node','tests/adventure_pact_tome_battle.mjs',str(out)],cwd=ROOT,check=True,timeout=60)
            verify(out);self.assertEqual(tree(out),frozen)


if __name__=='__main__':unittest.main()
