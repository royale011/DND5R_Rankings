"""Cross the real cold producer / JSON / preparation.mjs boundary."""
from datetime import date
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

from strength.adventure.card_evidence import AccessSources, book_fields, owned_base_book

ROOT = Path(__file__).resolve().parents[1]


def build(tmp, identity, lv):
    path = tmp/'projection.json'
    subprocess.run([sys.executable,'-m','strength.adventure.source_access',identity,str(lv),'--output',str(path)],
                   cwd=ROOT,env={**os.environ,'DND5R_SOURCE_ONLY_ROSTER':'1'},check=True)
    packet=json.loads(path.read_text(encoding='utf8'))
    assert packet['producer_sha256'] and packet['source_spell_count']>100
    assert all('weight' in r and r['alternatives'] for r in packet['profiles'])
    return path, packet


NODE = r'''
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createCapabilityCatalog} from './strength/adventure/capabilities.mjs';
import {createPreparationPlanner} from './strength/adventure/preparation.mjs';
const packet=JSON.parse(fs.readFileSync(process.argv[1],'utf8'));
const catalog=createCapabilityCatalog({...packet,adapters:[]});
for(const row of packet.profiles) for(const alt of row.alternatives){
  assert(alt.planner,'an evidenced source alternative disappeared');
  const actorId='fixed';
  const planner=createPreparationPlanner({catalog,actorId,...alt.planner});
  const s=planner.access;
  assert.equal(s.prepCapacity,s.ordinaryPrepared.length+alt.occupancy.confirmedVacancies);
  if(s.cls==='Bard'){
    assert.equal(s.ordinaryPrepared.length,0);
    assert(alt.learnedSlots.length>0);
    assert(!s.grants.some(g=>g.acquisition==='class-list'));
    for(const name of alt.selectedBuild.selected.filter(n=>s.alwaysPrepared.includes(n)))
      assert(alt.learnedSlots.includes(name),'always-prepared grant must not refund a paid learned selection');
    continue;
  }
  const wizard=s.cls==='Wizard', route=wizard?'longBook':'class-list';
  const pool=wizard?s.longBook:Object.keys(alt.inventory);
  const drop=s.ordinaryPrepared[0];
  const add=pool.find(n=>!s.prepared.includes(n)&&alt.prints[n].rank>0);
  assert(drop && add,'each produced alternative must support the round trip');
  if(wizard){
    assert.equal(s.ordinaryPrepared.length,alt.selectedBuild.selected.filter(n=>!s.alwaysPrepared.includes(n)).length);
    assert.deepEqual([...s.ordinaryPrepared].sort(),alt.selectedBuild.selected.filter(n=>!s.alwaysPrepared.includes(n)));
    assert(s.longBook.includes(drop));
    assert(s.grants.some(g=>g.route==='book-ritual'&&s.longBook.includes(g.resource)));
    assert(Object.keys(alt.inventory).some(n=>alt.prints[n].rank>0&&!s.longBook.includes(n)&&!s.grants.some(g=>g.resource===n&&g.route==='prepared'&&g.acquisition==='acquired')));
  }else{
    assert(s.grants.some(g=>g.resource===add&&g.acquisition==='class-list'));
    assert(!s.classListPrepared.includes(add));
  }
  function swap(id,from,to){
    planner.registerWindowGrant({id,sourceRef:alt.subjectRef,actorId,eventId:id,windowKind:'long-rest',accessRoute:route,
      cls:s.cls,minLevel:s.level,maxLevel:s.level,remainingChanges:1,eligiblePool:[to],capacity:s.prepCapacity,mode:'replace'});
    const token=planner.openWindow({id,actorId,kind:'long-rest',completed:true},id);
    planner.commitPrep(token,{ordinaryPrepared:planner.access.ordinaryPrepared.map(n=>n===from?to:n),formulaPrepared:[]});
  }
  swap('one',drop,add);swap('two',add,drop);
  assert(planner.access.ordinaryPrepared.includes(drop));
  assert.deepEqual(planner.access.longBook,s.longBook);
  assert(!planner.access.classListPrepared.includes(add));
  if(wizard && alt.occupancy.confirmedVacancies){
    const fill=pool.filter(n=>!planner.access.prepared.includes(n)).slice(0,alt.occupancy.confirmedVacancies);
    assert.equal(fill.length,alt.occupancy.confirmedVacancies);
    planner.registerWindowGrant({id:'fill',sourceRef:alt.subjectRef,actorId,eventId:'fill',windowKind:'long-rest',accessRoute:route,
      cls:s.cls,minLevel:s.level,maxLevel:s.level,remainingChanges:fill.length,eligiblePool:fill,capacity:s.prepCapacity,mode:'refill'});
    const token=planner.openWindow({id:'fill',actorId,kind:'long-rest',completed:true},'fill');
    planner.commitPrep(token,{ordinaryPrepared:[...planner.access.ordinaryPrepared,...fill],formulaPrepared:[]});
    assert.equal(planner.access.ordinaryPrepared.length,14);
    assert.equal(planner.access.alwaysPrepared.length,5);
    assert.equal(planner.access.prepared.length,19);
  }
}
'''


def check_wizards(packet):
    assert sorted(round(r['weight'],5) for r in packet['profiles']) == [.0175,.0175,.0525,.0525,.215,.645]
    counts = {}
    for row in packet['profiles']:
        for a in row['alternatives']:
            p = a['planner']['profile']
            prep, book = set(p['releasable']), set(p['longBook'])
            always=set(a['planner']['alwaysPrepared'])
            assert a['occupancy']['reportedLimit']==14
            assert len(prep)==len(set(a['selectedBuild']['selected'])-always)
            assert p['prepCapacity']==14
            assert a['occupancy']['confirmedVacancies']==len(set(a['selectedBuild']['selected'])&always)
            if a['occupancy']['confirmedVacancies']:
                assert a['occupancy']['vacancyRuleRef']['path']=='5etools-src/data/book/book-xphb.json'
            assert len(book) == 22 and prep <= book == set(p['shortBook'])
            assert not p['fullLongPreparation'] and not a['learnedSlots']
            witness = a['cardWitness']
            scout = witness['sheet'] == '侦察卡'
            feat = bool(witness['featAt'])
            counts[scout,feat] = counts.get((scout,feat),0)+1
            assert witness['replacements'] == ([{'removed':'Feather Fall','acquired':'Silvery Barbs'}] if scout else [])
            keep, lose = ('Silvery Barbs','Feather Fall') if scout else ('Feather Fall','Silvery Barbs')
            assert keep in prep and lose not in book
            assert ('Fireball' in book)==(not scout)
            assert ('Fireball' in prep)==(not scout and not feat)
            expected = {'Chromatic Orb','Shatter','Fireball','Vitriolic Sphere','Wall of Force'} if feat else set()
            grants = a['planner']['grants']
            features = [g for g in grants if a['grantBasis'][g['id']]=='evocation-adept-always']
            assert {g['resource'] for g in features} == expected
            for g in features:
                assert g['route']=='prepared' and g['acquisition']=='acquired' and g['resource'] in always
                assert g['sourceRef']['path']=='5etools-src/data/feats.json'
                assert a['featureEvidence'][g['id']]['producer']['pointer'] == 'Card.base_access'
            assert not {'Shatter','Chromatic Orb','Vitriolic Sphere'} & book
            assert not any(g['basis'] in ('chosen','known','book','ritual') for g in a['gaps'])
            assert {g['resource'] for g in grants if a['grantBasis'][g['id']]=='spellbook'} == book
            assert not any(g['acquisition']=='class-list' for g in grants)
            if scout:
                ref = a['inventory']['Silvery Barbs']
                evidence = a['membershipEvidence']['Silvery Barbs']
                assert ref['pointer'].startswith('/SCC/Silvery Barbs/class/')
                assert evidence['membershipRef']==ref and evidence['owner']=='Wizard'
                assert a['prints']['Silvery Barbs']['source']=='SCC'
                assert evidence['classRef']==a['subjectRef']
    assert counts == {(False,False):1,(False,True):2,(True,False):1,(True,True):2}


class SourceAccessTests(unittest.TestCase):
    def test_efa_artificer_keeps_paid_feat_sources_without_inventing_a_book(self):
        with tempfile.TemporaryDirectory(prefix='artificer-access-') as folder:
            _,packet=build(Path(folder),'Artificer',9)
            seen=0
            for family in packet['profiles']:
                for alt in family['alternatives']:
                    self.assertIsNotNone(alt['cardWitness'])
                    self.assertEqual(alt['subjectRef'],alt['classRef'])
                    self.assertTrue(alt['planner']['profile']['fullLongPreparation'])
                    self.assertEqual(alt['representedSpellbook'],[])
                    self.assertEqual(alt['occupancy']['rulePreparationLimit'],9)
                    self.assertFalse([g for g in alt['gaps'] if g['basis'] in ('known','chosen','capacity')])
                    feats=[g for g in alt['planner']['grants'] if alt['grantBasis'][g['id']]=='evocation-adept-always']
                    if alt['cardWitness']['featAt']:
                        seen+=1
                        self.assertEqual({g['resource'] for g in feats},{'Chromatic Orb','Shatter','Fireball'})
                        for g in feats:
                            self.assertEqual(g['route'],'prepared')
                            self.assertEqual(g['sourceRef']['path'],'5etools-src/data/feats.json')
                    else:self.assertEqual(feats,[])
            self.assertEqual(seen,4)

    def test_all_late_wizard_histories_keep_their_common_paid_evidence(self):
        with tempfile.TemporaryDirectory(prefix='source-access-') as folder:
            _,packet=build(Path(folder),'Wizard',17)
            ambiguous=[]
            for family in packet['profiles']:
                for alt in family['alternatives']:
                    self.assertIsNotNone(alt['planner'])
                    self.assertTrue(alt['representedSpellbook'])
                    self.assertFalse([g for g in alt['gaps'] if g['basis'] in ('book','known','chosen')])
                    evidence=alt['cardWitness']
                    if evidence.get('featAtAlternatives'):
                        ambiguous.append(evidence)
                        self.assertIsNone(evidence['featAt'])
                        self.assertGreater(len(evidence['featAtAlternatives']),1)
                        self.assertEqual(len(alt['planner']['alwaysPrepared']),5)
            self.assertTrue(ambiguous)

    def test_actual_supplement_class_variant_is_qualified_without_optional_list_guessing(self):
        source=AccessSources()
        hit=source.rows('5etools-src/data/spells/spells-xge.json','spell')[('Absorb Elements','XGE')][0]
        raw=hit[0]
        ref,proof=source.list_member(raw,'Wizard','XPHB',(raw,{'Wizard'}))
        self.assertIn('/classVariant/',ref['pointer'])
        self.assertEqual(proof['rule'],'selected-source-extension')
        self.assertEqual(proof['definedInSource'],'XGE')
        self.assertIsNone(source.list_member(raw,'Cleric','XPHB',(raw,{'Wizard'}))[0])

    def test_real_source_planner(self):
        for identity,level in [('Wizard',9),('Cleric',5),('Bard',5)]:
            with self.subTest(identity=identity),tempfile.TemporaryDirectory(prefix='source-access-') as folder:
                path,packet=build(Path(folder),identity,level)
                if identity=='Wizard':
                    check_wizards(packet)
                if identity=='Cleric':
                    for row in packet['profiles']:
                        for a in row['alternatives']:
                            assert 'Speak with Dead' in a['inventory'] and 'True Resurrection' not in a['inventory']
                            assert 'Guidance' not in a['planner']['profile']['releasable']
                            assert a['inventory']['Speak with Dead']['path'].endswith('spells/sources.json')
                            assert a['occupancy']['confirmedVacancies']==0
                subprocess.run(['node','--input-type=module','-e',NODE,str(path)],cwd=ROOT,check=True)

    def test_real_warlock_lanes(self):
        with tempfile.TemporaryDirectory(prefix='source-access-') as folder:
            _,packet=build(Path(folder),'Warlock',11)
            for row in packet['profiles']:
                for a in row['alternatives']:
                    p=a['planner']['profile']; grants=a['planner']['grants']
                    assert 'True Seeing' in p['arcanum'] and p['formulaBook'] is None
                    assert not set(p['arcanum']) & set(p['known'])
                    assert any(g['route']=='book-ritual' and g['resource']=='Detect Magic' for g in grants)
                    assert not any(g['resource']=='Detect Magic' and g['route']=='prepared' and g['acquisition']=='acquired' for g in grants)
                    assert any(g['resource']=='Contact Other Plane' and g['route']=='direct' for g in grants)

    def test_extra_positions_are_not_a_template_mismatch(self):
        row = dict(releasable=['paid choice'], longBook=['other acquisition'], known=['paid choice','from feature'])
        card = dict(fields=book_fields(row), growthBook=['latent acquisition'])
        assert owned_base_book(row,card) == {'paid choice','other acquisition','latent acquisition'}
        assert owned_base_book(dict(row,releasable=['replacement']),card) == {'replacement','other acquisition'}

    def test_legacy_membership_needs_selected_print_and_actual_owner(self):
        public = Mock(spec=AccessSources)
        ref = {'pointer':'/SCC/Silvery Barbs/class/2'}
        public.membership.side_effect = lambda s,n,c,cs: ref if (s,n,c,cs)==('SCC','Silvery Barbs','Wizard','PHB') else None
        public.source_extension.return_value=None
        public.rows.return_value = {}
        public.publication.side_effect = lambda s: (date(2021 if s=='SCC' else 2024,1,1), {'sourceId':s})
        r = dict(name='Silvery Barbs',source='SCC',level=1)
        def lookup(rec=r, cls='Wizard', source='XPHB', selected=None):
            return AccessSources.list_member(public,rec,cls,source,selected or (r,{'Wizard','Cleric'}))[0]
        assert lookup()==ref and lookup(cls='Cleric') is None and lookup(source='TCE') is None
        assert lookup(selected=(dict(r,source='PHB'),{'Wizard'})) is None
        assert lookup(selected=(r,{'Cleric'})) is None
        assert lookup(rec=dict(r,reprintedAs=['Silvery Barbs|Other'])) is None
        public.rows.return_value = {('Silvery Barbs','XPHB'):[object()]}
        assert lookup() is None


if __name__=='__main__':
    unittest.main()
