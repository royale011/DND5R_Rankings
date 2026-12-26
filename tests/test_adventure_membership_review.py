"""Exact public list witnesses; the small SQLite locator is only a project fixture."""
from copy import deepcopy
import gzip
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from dpr.resource_matrix.model import spell_data
from strength.adventure import card_evidence, membership_review as review
from strength.adventure.access_evidence import DATA, ROOT
from strength.adventure.source_inventory import pointer
from strength.resources.schema import SCHEMA, digest, resource_id

POLICY = json.loads((ROOT/'strength/resources/edition-permissions.json').read_bytes())
PATHS = {r['source']:r['source_files'][0] for r in POLICY['editions']}
MOON = 'CrookedMoon24'
TAMER = 'HelianasGuidetoMonsterHunting'


def raw(ref):
    data = (ROOT/ref['path']).read_bytes()
    assert hashlib.sha256(data).hexdigest() == ref['sha256']
    obj = pointer(json.loads(data), ref['pointer'])
    if 'object_sha256' in ref:
        assert digest(obj) == ref['object_sha256']
    return obj


def partner(src, i):
    return json.loads((ROOT/PATHS[src]).read_bytes())['spell'][i]


def make_index(folder, src):
    path = PATHS[src]
    payload = (ROOT/path).read_bytes()
    file = folder/'resource-index.sqlite3'
    db = sqlite3.connect(file)
    try:
        db.executescript(SCHEMA)
        db.execute('INSERT INTO publication VALUES(?,?,?,?)', (src,'partner',src,1))
        db.execute('INSERT INTO input_file VALUES(?,?,?,?)', (path,digest(payload),None,'partner'))
        for i,r in enumerate(json.loads(payload)['spell']):
            if r['source'] != src:
                continue
            loc = f'/spell/{i}'
            db.execute('INSERT INTO resource VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                       (resource_id('spell',src,r['name']), 'spell',src,r['name'],'','choice','actor','',
                        path+'#'+loc,digest(r),path,loc,r.get('page'),'{}'))
        db.commit()
    finally:
        db.close()
    (folder/'resource-manifest.json').write_text(json.dumps({'files':{file.name:digest(file.read_bytes())}}))


class MembershipReview(unittest.TestCase):
    def setUp(self):
        self.s = review.ReviewedSources()
        self.m = spell_data()

    def denied(self, rec, cls, cs, model, classification='unknown'):
        self.assertEqual(self.s.list_member(rec,cls,cs,model), (None,None))
        why = self.s.explain(rec,cls,cs,model)
        self.assertEqual(json.loads(json.dumps(why, allow_nan=False))['classification'], classification)
        for ref in why['sources']:
            raw(ref)
        return why

    def test_selected_rows_not_book_or_name_permissions(self):
        for src,i,cls,cs,field,j in (
                (MOON,1,'Druid','XPHB','fromClassList',1),
                ('GrimHollowPG24',0,'Druid','XPHB','fromClassList',0),
                (TAMER,3,'Tamer',TAMER,'fromClassList',2),
                (TAMER,0,'Wizard','PHB','fromClassList',3),
                ('ObojimaTalesYatamon',0,'Bard','XPHB','fromClassList',0),
                ('ObojimaTallGrass',0,'Wizard','PHB','fromClassList',4),
                ('BookOfEbonTides',0,'Druid','PHB','fromClassListVariant',0),
                ('ExploringEberron24',0,'Artificer','EFA','fromClassList',3),
                ('ValdaPlayerPack2',0,'Warlock','XPHB','fromClassList',0)):
            with self.subTest(src=src, cls=cls):
                rec = partner(src,i)
                model = self.m.get(rec['name'])
                self.assertEqual(card_evidence.AccessSources().list_member(rec,cls,cs,model), (None,None))
                ref, detail = self.s.list_member(rec,cls,cs,model)
                self.assertEqual((ref['path'],ref['pointer']), (PATHS[src],f'/spell/{i}/classes/{field}/{j}'))
                self.assertEqual(raw(detail['printingRef']),rec)
                self.assertEqual(raw(ref),rec['classes'][field][j])
                self.assertEqual(raw(detail['publisherRef'])['json'],src)
                self.assertIn(PATHS[src],raw(detail['editionPermissionRef'])['source_files'])
                self.assertEqual(raw(detail['ownerRef'])['source'],cs)
                self.assertEqual(detail.get('definedInSource'),src if field.endswith('Variant') else None)

    def test_cross_print_false_positive_guards(self):
        rec = partner(MOON,1)
        old = partner(MOON,0)  # same file, same name and even the same labelled Druid row
        self.assertEqual((old['name'], old['source']), (rec['name'],'CrookedMoon14'))
        self.denied(old,'Druid','XPHB',None)
        self.denied(rec,'Wizard','XPHB',(rec,{'Wizard'}))
        self.denied(rec,'Druid','XPHB',(old,{'Druid'}))
        self.denied({**rec,'entries':['changed']},'Druid','XPHB',None)
        self.denied({**rec,'level':True},'Druid','XPHB',None)
        self.denied(partner(TAMER,0),'Wizard','XPHB',None)
        self.denied(partner('ObojimaTallGrass',0),'Wizard','XPHB',None)
        self.denied(partner('ExploringEberron24',0),'Cleric','XPHB',None)  # Arcana subclass is not Cleric base list
        self.denied(partner('BookOfEbonTides',0),'Druid','XPHB',None)
        self.denied(partner('FoEQuickstone',4),'Wizard','XPHB',None)  # unresolved _copy
        self.denied({**rec,'source':'Unreviewed'},'Druid','XPHB',None)
        with patch.dict(review._PINS['collections'],{MOON:'0'*64}):
            self.denied(rec,'Druid','XPHB',None)

    def test_real_replacements_and_list_changes(self):
        for old,new,cls in [('Feeblemind','Befuddlement','Wizard'),
                            ('Summon Draconic Spirit','Summon Dragon','Druid'),
                            ('Branding Smite','Shining Smite','Paladin')]:
            m = self.m[old]
            self.assertIn(cls,m[1])
            why = self.denied(m[0],cls,'XPHB',m,'replaced')
            selected, uid, current, rule = map(raw,why['sources'])
            self.assertEqual((selected,uid,current['name'],current['source']), (m[0],new+'|XPHB',new,'XPHB'))
            self.assertIn('replace versions from older books',rule['entries'][0])
        m = self.m['Shatter']
        before = self.s.rows(f'{DATA}/spells/spells-phb.json','spell')['Shatter','PHB'][0][0]
        old, detail = self.s.list_member(before,'Warlock','PHB',m)
        self.assertEqual(raw(old),{'name':'Warlock','source':'PHB'})
        self.assertEqual(detail['rule'],'exact')
        self.denied(m[0],'Warlock','XPHB',m,'ineligible')
        old_aid = self.s.rows(f'{DATA}/spells/spells-phb.json','spell')['Aid','PHB'][0][0]
        why = self.denied(old_aid,'Bard','PHB',(old_aid,{'Bard'}))
        self.assertTrue(any(raw(ref).get('definedInSource')=='TCE' for ref in why['sources']))

    def test_inherited_contract_and_input_integrity(self):
        parent = card_evidence.AccessSources()
        for n,c,cs in [('Shatter','Wizard','XPHB'),('Absorb Elements','Wizard','XPHB'),
                       ('Tortoise Shell','Artificer','EFA')]:
            m = self.m[n]; snapshot = deepcopy(m)
            self.assertEqual(parent.list_member(m[0],c,cs,m), self.s.list_member(m[0],c,cs,m))
            self.assertEqual(self.s.explain(m[0],c,cs,m)['classification'],'inherited')
            self.assertEqual(snapshot,m)
        self.denied({**self.m['Shatter'][0],'entries':[]},'Wizard','XPHB',None)

    def test_current_selectors_and_project(self):
        subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--selectors'],
                       env={**os.environ,'PYTHONPATH':str(ROOT),'DND5R_SOURCE_ONLY_ROSTER':'1'},
                       check=True,timeout=108)


def selectors():
    from strength.resources.sources import admitted_files
    trace = ROOT/'data/strength/corrections/resource-choices-20261204/resource-bare-source-trace.json.gz'
    payload = trace.read_bytes()
    assert digest(payload) == '84cac7ee96e9ef03bb55eca69c3c828b9575febe81d0826a283fd7945cca16ce'
    rows = json.loads(gzip.decompress(payload))
    prefix = '5etools-homebrew/'
    tree = {k[len(prefix):]:v for k,v in rows['upstream']['blobs'].items() if k.startswith(prefix)}
    from strength.resources.upstream import working_tree
    actual_tree=working_tree(ROOT/'5etools-homebrew')
    files = {p:s for p,kind,s in admitted_files() if kind=='partner'}
    for src,stamp in review._PINS['collections'].items():
        p = PATHS[src]
        assert actual_tree[p[len(prefix):]]==tree[p[len(prefix):]]
        assert src in files[ROOT/p] and stamp == rows['input_sha256s'][p] == digest((ROOT/p).read_bytes())
    import casting_book as cb, character_spells as cs
    key = 'Druid/Circle of the Old Ways/'+MOON
    n = 'Summer Winds'
    assert n in cb.legal_list(key,'',False) and cs.db(key,False)[n] == partner(MOON,75)
    delivery = 'Paladin/Oath of Delivery/ObojimaTalesYatamon'
    assert 'Airbag' not in cs.db(delivery,False) and cs.db(delivery,True)['Airbag']['source']=='ObojimaTalesYatamon'
    assert 'Airbag' not in cb.legal_list(delivery,'',True)
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        make_index(folder,MOON)
        from strength.adventure import source_review
        packet = source_review.build(key,3,index=folder)
        builds = [a for row in packet['profiles'] for a in row['alternatives']]
        assert builds
        for a in builds:
            e = a['membershipEvidence'][n]
            assert e['rule']=='selected-public-print-list' and raw(e['spellRef']) == cs.db(key,False)[n]
            assert e['membershipRef']['pointer']=='/spell/75/classes/fromClassList/1'
            assert raw(e['membershipRef'])=={'name':'Druid','source':'XPHB'}
            assert a['membershipEvidence']['Ancestral Communion']['rule']=='subclassSpells'
            assert 'Arboreal Curse' not in a['inventory']


if __name__ == '__main__':
    if sys.argv[1:] == ['--selectors']:
        selectors()
    else:
        unittest.main()
