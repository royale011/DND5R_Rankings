"""Mapped careers from the cold producer, including copies and partner spell columns."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

from strength.adventure import inputs
from strength.adventure.source_access import build, stamp
from strength.adventure.source_inventory import pointer

ROOT = Path(__file__).resolve().parents[1]
CLERIC = '5etools-src/data/class/class-cleric.json'
CROOKED = '5etools-homebrew/collection/Avantris; Crooked Moon.json'
UA = '5etools-unearthed-arcana/subclass/Unearthed Arcana - Wizard Revisited.json'
RULE = 'Rankings/法师/神圣奇术/README.md'


@lru_cache(maxsize=16)
def source(path):
    data = (ROOT/path).read_bytes()
    return hashlib.sha256(data).hexdigest(), json.loads(data) if path.endswith('.json') else data.decode('utf8')


def resolve(ref):
    sha,doc = source(ref['path'])
    assert sha == ref['sha256'] and ref['visibility']=='public'
    if isinstance(doc,str):
        assert '\n### '+ref['pointer']+'\n' in doc
        return doc
    return pointer(doc,ref['pointer'])


def actual(domain, lv, path, index):
    key = 'Wizard/Theurgy/'+domain
    packet = build(key,lv)
    # Compare with the actual returned alternatives, not a matching sheet
    # template, unnormalized publication.innateKnown, or union over variants.
    raw = inputs.produce(key,lv)
    assert packet['input_sha256']==stamp(raw)
    pairs = []
    for row,other in zip(packet['profiles'],raw['profiles'],strict=True):
        assert row['weight']==other['weight']
        for a,p in zip(row['alternatives'],other['alternatives'],strict=True):
            assert a['planner'] and a['sheetWitness'] and a['profile_sha256']==stamp(p)
            m = a['mapping']
            assert m['domainIdentity']=='Cleric/'+domain
            assert (m['domainRef']['path'],m['domainRef']['pointer'])==(path,'/subclass/'+str(index))
            d = resolve(m['domainRef'])
            assert d['className']=='Cleric' and d['name']+'/'+d['source']==domain
            assert a['subjectRef']==m['ruleRef'] and a['subjectRef']['path']==RULE
            assert a['subjectRef']['pointer']=='神圣奇术规则（by 落雨随枫）'
            resolve(m['ruleRef']); resolve(m['initiateRef'])
            assert m['originalUARef']['path']==UA and m['originalUARef']['pointer']=='/subclass/0'
            assert resolve(m['originalUARef'])['source']=='UAWizardRevisited'
            w = resolve(a['classRef'])
            assert (w['name'],w['source'],a['classRef']['pointer'])==('Wizard','XPHB','/class/1')
            stages = [g for g in a['gaps'] if g['basis']=='mapped-effect']
            assert [g['level'] for g in stages]==[x for x in (3,6,10,14) if x<=lv]
            assert all(resolve(g['ruleRef']) and g['domainRef']==m['domainRef'] for g in stages)
            assert all(g['sourceRef']!=m['originalUARef'] for g in a['planner']['grants'])
            profile = a['planner']['profile']
            assert not profile['fullLongPreparation'] and not a['learnedSlots']
            assert not any(g['acquisition']=='class-list' for g in a['planner']['grants'])
            book = set(profile['longBook'])
            assert book and sorted(book)==a['representedSpellbook']
            assert set(profile['shortBook'])==(book if lv>=5 else set())
            assert 0<len(book)<=6+2*(lv-1)
            assert set(a['selectedBuild']['selected'])==set(p['releasable'])
            always = set(a['planner']['alwaysPrepared'])
            assert set(profile['known'])==set(profile['releasable'])==(set(p['releasable']) & book)-always
            cap = w['preparedSpellsProgression'][lv-1]
            assert len(profile['known'])<=profile['prepCapacity']<=cap==a['occupancy']['rulePreparationLimit']
            assert profile['prepCapacity']==len(profile['known'])+a['occupancy']['confirmedVacancies']
            journal = a['mappedBookEvidence']['replacements']
            assert len(journal)==len({r['level'] for r in journal})
            for r in journal:
                n = r['resource']
                assert n in book and r['removed'] not in book
                assert 3<=r['level']<=lv and 0<a['prints'][n]['rank']<=(r['level']+1)//2
                assert any(g['resource']==n and g['route']=='prepared' and g['sourceRef']==m['initiateRef'] for g in a['planner']['grants'])
                qualifier = resolve(r['qualificationRef'])
                if r['rule']=='domain': assert n.casefold() in qualifier.casefold()
                else: assert qualifier['name']=='Cleric'
            receipt = a['mappedBookEvidence']['normalization']
            if receipt:
                assert receipt['removed']==p['barbsPayment']['payer'] and receipt['removed'] not in book
                assert receipt['acquired']=='Silvery Barbs' and receipt['acquired'] in profile['known']
            pairs.append((a,p))
    assert pairs
    return packet,pairs


class MappedAccessTests(unittest.TestCase):
    def test_current_life_paid_book_and_normalized_choices(self):
        for lv in (3,6,9,10,14):
            with self.subTest(level=lv):
                packet,pairs = actual('Life Domain/XPHB',lv,CLERIC,38)
                for a,p in pairs:
                    j = a['mappedBookEvidence']; book = set(a['representedSpellbook'])
                    assert len(book)==6+2*(lv-1) and a['planner']['profile']['prepCapacity']==p['prepCapacity']
                    assert len(j['domainRows'])==10 and j['domainRows']['bless']['pointer']=='/subclassFeature/213/entries/1/rows/0/1'
                    assert j['replacements'][0]['resource']=='Bless' and j['replacements'][0]['removed']=='Misty Step'
                    assert 'Bless' not in a['planner']['alwaysPrepared'] and ('Cure Wounds' in book)==(lv>=4)
                    assert ('Healing Word' in book)==(lv>=13) and 'Mass Heal' not in book
                    if lv==9 and p['evocation']:
                        assert {'Shatter','Chromatic Orb'} <= set(a['planner']['alwaysPrepared'])-book
                        assert ('Fireball' in book)==(j['career']=='混合卡')
                if lv==3:
                    # Exercise the actual JS planner, not only the serializer:
                    # unprepared book ritual and paid-but-not-prepared Bless.
                    subprocess.run(['node','--input-type=module','-e',JS],cwd=ROOT,check=True,
                                   input=json.dumps(packet),text=True)

    def test_legacy_peace_copy_and_level_thirteen_lock(self):
        for lv in (3,6,10,14,17):
            with self.subTest(level=lv):
                _,pairs = actual('Peace Domain/TCE',lv,CLERIC,35)
                for a,p in pairs:
                    m = a['mapping']; j = a['mappedBookEvidence']
                    parent, = m['inheritedDomainRefs']
                    assert parent['pointer']=='/subclass/34' and resolve(parent)['classSource']=='PHB'
                    assert resolve(m['domainRef'])['_copy']['classSource']=='PHB'
                    balm, = [f for f in m['domainFeatures'] if f['name']=='Channel Divinity: Balm of Peace']
                    assert resolve(balm['featureRef'])['level']==3 and resolve(balm['bodyRef'])['level']==2
                    assert j['domainRows']['heroism']['pointer']=='/subclassFeature/109/entries/3/entries/2/rows/0/1'
                    assert all(r['rule']==('domain' if r['level']<=12 else 'cleric-after-domain') for r in j['replacements'])
                    book = set(a['representedSpellbook'])
                    assert ('Healing Word' in book)==(lv>=13) and ('Cure Wounds' in book)==(lv>=14)
                    if lv>=14:
                        assert all(n in {n.casefold() for n in book} for n in j['domainRows'])
                        assert j['replacements'][10]['resource']=='Healing Word'
                        ritual, = [g for g in a['planner']['grants'] if g['resource']=="Rary's Telepathic Bond" and g['route']=='book-ritual']
                        assert ritual['book']=='longBook' and ritual['sourceRef']==a['classFeatures']['Ritual Adept']
                    assert len(book)==6+2*(lv-1)

    def test_partner_harvest_one_column_and_no_cantrip_unlock(self):
        for lv in (3,6,10,14):
            with self.subTest(level=lv):
                _,pairs = actual('Harvest Domain/CrookedMoon24',lv,CROOKED,13)
                growing_preparations = set()
                for a,p in pairs:
                    j = a['mappedBookEvidence']; book = set(a['representedSpellbook'])
                    branch = j['branch']
                    assert len(j['domainRows'])==6 and branch in ('Growing','Sowing','Reaping')
                    assert not {'Guidance','Chill Touch','Druidcraft','Healing Word'} & book
                    assert not {'Growing','Sowing','Reaping','Guidance','Druidcraft','Chill Touch'} & set(a['planner']['alwaysPrepared'])
                    assert all(r['rule']=='domain' and r['level']!=3 for r in j['replacements'])
                    if lv>=10:
                        assert any(g['basis']=='arcane-initiate' and g['resource']=='Healing Word' for g in a['gaps'])
                    assert ('Summer Winds' in book)==(branch=='Growing' and lv>=5)
                    if branch=='Growing':
                        assert j['domainRows']['summer winds']['pointer']=='/subclassFeature/113/entries/1/rows/0/2'
                        if lv>=6:
                            hit = resolve(a['prints']['Summer Winds']['sourceRef'])
                            assert hit['name']=='Summer Winds' and hit['source']=='CrookedMoon24'
                            growing_preparations.add('Summer Winds' in a['planner']['profile']['known'])
                if lv==6: assert growing_preparations=={True,False}


JS = '''
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createCapabilityCatalog} from './strength/adventure/capabilities.mjs';
import {createPreparationPlanner} from './strength/adventure/preparation.mjs';
const packet=JSON.parse(fs.readFileSync(0,'utf8'));
const catalog=createCapabilityCatalog({...packet,adapters:[]});
for(const row of packet.profiles) for(const alt of row.alternatives){
  const actorId='Theurgist';
  const planner=createPreparationPlanner({actorId,catalog,...alt.planner});
  const s=planner.access;
  assert.equal(s.prepCapacity,6);
  assert.equal(s.ordinaryPrepared.length,6);
  assert.equal(s.alwaysPrepared.length,0);
  assert(s.longBook.includes('Bless') && !s.prepared.includes('Bless'));
  assert(s.grants.some(g=>g.route==='book-ritual' && g.resource==='Detect Magic'));
  assert(!s.prepared.includes('Detect Magic'));
  assert(!s.longBook.includes('Cure Wounds'));
  planner.registerWindowGrant({id:'rest',sourceRef:alt.classFeatures.Spellcasting,actorId,eventId:'rest',windowKind:'long-rest',
    accessRoute:'longBook',cls:s.cls,minLevel:s.level,maxLevel:s.level,remainingChanges:1,eligiblePool:['Bless'],capacity:6,mode:'replace'});
  const token=planner.openWindow({id:'rest',actorId,kind:'long-rest',completed:true},'rest');
  planner.commitPrep(token,{ordinaryPrepared:[...s.ordinaryPrepared.slice(1),'Bless'],formulaPrepared:[]});
  assert(planner.access.ordinaryPrepared.includes('Bless'));
  assert.equal(planner.access.ordinaryPrepared.length,6);
}
'''
