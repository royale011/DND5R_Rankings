"""Public source lookup is not acquisition. Exercise both sides of the projection."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import unittest
from unittest.mock import patch

from strength.adventure import inputs, source_inheritance as inheritance
from strength.adventure.access_evidence import PublicSources, ROOT
from strength.adventure.source_access import build, stamp
from strength.adventure.source_inventory import pointer


def raw(ref):
    data = (ROOT/ref['path']).read_bytes()
    assert hashlib.sha256(data).hexdigest()==ref['sha256']
    return pointer(json.loads(data),ref['pointer'])


def alternatives(identity,level):
    packet = build(identity,level)
    actual = inputs.produce(identity,level)
    assert packet['input_sha256']==stamp(actual)
    assert {p['path'] for p in packet['producers']} >= {
        'docs/work-notes/published-coverage/library.py','strength/adventure/source_inheritance.py'}
    manifest = {r['sourceId']:r for r in packet['sources']}
    for row,family in zip(packet['profiles'],actual['profiles'],strict=True):
        assert row['weight']==family['weight']
        for a,p in zip(row['alternatives'],family['alternatives'],strict=True):
            assert a['planner'] and a['profile_sha256']==stamp(p)
            receipt = a['subjectComposition']
            assert receipt['selectedRef']==a['subjectRef']
            for step in receipt['steps']:
                for r in (step['parentRef'],step['copyRef'],step['selectedRef'],*step['operations']):
                    assert manifest[r['sourceId']]==r
                assert raw(step['selectedRef'])['_copy']==raw(step['copyRef'])
            for origin in receipt['fieldOrigins'].values():
                for r in origin if isinstance(origin,list) else [origin]:
                    assert manifest[r['sourceId']]==r
            yield a,p


class SourceInheritanceTests(unittest.TestCase):
    def test_direct_current_and_selected_legacy_raw_rows(self):
        public = PublicSources()
        with inputs.full_vocabulary() as m:
            for k in ('Wizard','Artificer','Cleric/Life Domain/XPHB'):
                s = m[0][k]; record = public.subject(s)
                self.assertEqual(record.value,s.obj)
                self.assertEqual(raw(record.raw_ref),s.obj)
                self.assertIsNone(record.evidence())
            s = m[0]['Wizard/War Magic/XGE']; record = public.subject(s)
            self.assertEqual(record.value,s.obj)
            self.assertNotEqual(record.value,raw(record.raw_ref))
            step, = record.steps
            self.assertEqual(step['selectedRef']['pointer'],'/subclass/17')
            self.assertEqual(step['parentRef']['pointer'],'/subclass/16')
            self.assertEqual(raw(step['copyRef'])['classSource'],raw(step['parentRef'])['classSource'])
            self.assertNotIn('page',raw(record.raw_ref))
            self.assertEqual(record.origins['page']['pointer'],'/subclass/16/page')
            self.assertEqual(record.origins['subclassFeatures']['pointer'],'/subclass/17/subclassFeatures')
            self.assertEqual({k:raw(v) for k,v in record.origins.items()},s.obj)

    def test_war_magic_positions_are_from_each_actual_alternative(self):
        books = set()
        for a,p in alternatives('Wizard/War Magic/XGE',4):
            positions = set(p['releasable']) | set(p['longBook']) | set(p['shortBook'])
            book = set(a['representedSpellbook'])
            self.assertTrue(book)
            self.assertEqual(book,positions.intersection(a['inventory']))
            self.assertEqual(set(a['planner']['profile']['releasable']),set(p['releasable']) & book)
            self.assertFalse(a['planner']['profile']['fullLongPreparation'])
            self.assertFalse(any(g['acquisition']=='class-list' for g in a['planner']['grants']))
            self.assertTrue(any(g['basis']=='book' for g in a['gaps']))
            books.add(tuple(sorted(book)))
        self.assertGreater(len(books),1)

    def test_inherited_schedule_and_verified_reprint_not_a_list_union(self):
        for a,p in alternatives('Cleric/Forge Domain/XGE',4):
            self.assertNotIn('additionalSpells',raw(a['subjectRef']))
            self.assertEqual(set(a['planner']['alwaysPrepared']),{'Heat Metal','Searing Smite','Magic Weapon','Identify'})
            for e in a['additionalSpellEvidence']:
                n = e['resource']
                self.assertIn(n,p['known'])
                self.assertTrue(e['grantRef']['pointer'].startswith('/subclass/28/additionalSpells/0/prepared/'))
                self.assertEqual(raw(e['grantRef']),n.lower())
                self.assertEqual(raw(e['reprintRef']),n+'|XPHB')
                self.assertEqual(raw(e['spellRef'])['source'],'XPHB')
                g, = [g for g in a['planner']['grants'] if g['resource']==n and a['grantBasis'][g['id']]=='always']
                self.assertEqual(g['sourceRef'],e['grantRef'])
            self.assertNotIn('Identify',a['inventory'])
            self.assertNotIn('Fabricate',a['planner']['alwaysPrepared'])

    def test_cross_file_ua_copy_explicit_uid_and_free_vs_prepared(self):
        for a,p in alternatives('Psion/Psi Warper/XUA2025PsionUpdate',4):
            child = a['subjectRef']; step, = a['subjectComposition']['steps']
            self.assertNotIn('subclassSpells',raw(child))
            self.assertNotEqual(child['path'],step['parentRef']['path'])
            ref = a['inventory']['Expeditious Retreat']
            self.assertEqual(ref['path'],step['parentRef']['path'])
            self.assertEqual(ref['pointer'],step['parentRef']['pointer']+'/subclassSpells/0')
            self.assertEqual(raw(ref),'Expeditious Retreat|XPHB')
            misty = {e['kind']:e for e in a['additionalSpellEvidence'] if e['resource']=='Misty Step'}
            self.assertEqual(misty.keys(),{'free','always'})
            self.assertIn('Misty Step',p['free'])
            self.assertIn('/innate/3/daily/1e/',misty['free']['grantRef']['pointer'])
            self.assertIn('/prepared/3/',misty['always']['grantRef']['pointer'])
            self.assertFalse(any(g['resource']=='Blink' and g['acquisition']=='acquired' for g in a['planner']['grants']))

    def test_real_partner_copy_is_a_printing_not_a_character(self):
        # No selected 5etools-homebrew class/subclass _copy in this registry.
        # Quickstone really does copy a partner spell across two collections.
        # Exercise the composition primitive, without adding it to any career.
        folder = ROOT/'5etools-homebrew/collection'
        files = [folder/'Keith Baker; Exploring Eberron - 2024.json',folder/'Keith Baker; Frontiers of Eberron Quickstone.json']
        pool = []
        for path in files:
            doc = json.loads(path.read_bytes())
            self.assertTrue(any(r.get('partnered') for r in doc['_meta']['sources']))
            pool.extend((path,r) for r in doc['spell'])
        child, = [r for p,r in pool if p==files[1] and r.get('_copy',{}).get('source')=='ExploringEberron24']
        with inputs.full_vocabulary():
            from library import compiled_record
            value = compiled_record(child,[r for _,r in pool])
            bound = inheritance.resolve(PublicSources(),files[1],'spell',value,pool)
        self.assertEqual(raw(bound.raw_ref),child)
        self.assertEqual(bound.steps[0]['parentRef']['path'],files[0].relative_to(ROOT).as_posix())
        self.assertNotIn('entries',child)
        self.assertEqual(raw(bound.origins['entries']),value['entries'])
        self.assertEqual(bound.origins['source']['path'],bound.raw_ref['path'])

    def test_missing_ambiguous_or_changed_copy_fails_closed(self):
        public = PublicSources()
        with inputs.full_vocabulary() as m:
            from library import registry
            s = m[0]['Wizard/War Magic/XGE']
            pool = [(p,r) for p,r in registry()[1]['subclass'] if p==s.path and r['name']==s.name and r['source']==s.source]
            child, = [item for item in pool if '_copy' in item[1]]
            parent, = [item for item in pool if '_copy' not in item[1]]
            changed = deepcopy(child[1]); changed['_copy']['_preserve'].clear()
            for bad,reason in [([child],'found 0'),([child,parent,parent],'found 2'),
                               ([(s.path,changed),parent],'changed raw')]:
                with self.subTest(reason=reason),self.assertRaisesRegex(inheritance.BindingGap,reason):
                    inheritance.resolve(public,s.path,'subclass',s.obj,bad)
            with self.assertRaisesRegex(inheritance.BindingGap,'does not reproduce'):
                inheritance.resolve(public,s.path,'subclass',{**s.obj,'page':-1},pool)

    def test_multiple_copy_operations_preserve_item_origins_not_child_indices(self):
        # A small disk-backed chain to exercise the compiler's supported edits;
        # no invented fixture is used in a producer or as a real-source case.
        rows = [dict(name='A',source='Test',classSpells=['middle']),
                dict(name='B',source='Test',_copy=dict(name='A',source='Test',_mod={
                    'classSpells':[dict(mode='prependArr',items='first'),dict(mode='appendArr',items=['last'])]})),
                dict(name='C',source='Test',_copy=dict(name='B',source='Test'))]
        with inputs.full_vocabulary(),TemporaryDirectory() as folder:
            from library import compiled_record
            root=Path(folder); path=root/'rows.json'
            with patch('strength.adventure.access_evidence.ROOT',root),patch.object(inheritance,'ROOT',root):
                def resolve():
                    path.write_text(json.dumps({'class':rows}))
                    public=PublicSources()
                    expected=compiled_record(rows[-1],rows)
                    return public,inheritance.resolve(public,path,'class',expected,[(path,r) for r in rows])
                public,record=resolve()
                self.assertEqual(len(record.steps),2)
                self.assertEqual(record.value['classSpells'],['first','middle','last'])
                coords=[record.ref_at(public,'classSpells',i)['pointer'] for i in range(3)]
                self.assertEqual(coords,['/class/1/_copy/_mod/classSpells/0/items','/class/0/classSpells/0',
                                         '/class/1/_copy/_mod/classSpells/1/items/0'])
                self.assertEqual([p['pointer'] for p in record.steps[0]['operations']],
                                 ['/class/1/_copy/_mod/classSpells/0','/class/1/_copy/_mod/classSpells/1'])
                rows[1]['_copy']['_mod']['classSpells'][0]['mode']='removeArr'
                with self.assertRaisesRegex(inheritance.BindingGap,'unreviewed copy operation.*_mod/classSpells/0'):
                    resolve()


if __name__=='__main__':
    unittest.main()
