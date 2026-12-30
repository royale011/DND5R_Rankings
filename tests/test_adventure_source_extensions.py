"""Source joins and a cold party boundary; the SQLite locator is a project fixture."""
from contextlib import closing
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dpr.resource_matrix.model import spell_data
from strength.adventure import inputs, source_access
from strength.adventure.access_evidence import DATA, ROOT
from strength.adventure.card_evidence import AccessSources
from strength.adventure.source_inventory import pointer
from strength.resources.schema import SCHEMA, digest, resource_id
from strength.resources.sources import admitted_files


DROPS = 'DnDBeyondDrops'
MIRROR = '5etools-homebrew/collection/D&D Beyond; D&D Beyond Drops.json'
# Independently transcribed from the reviewed spell rows, in source order.
PRINTS = [
    ('Astral Flood', 3, 'list', 'Bard Cleric Sorcerer Warlock Wizard'),
    ('Buzzing Bee', 1, 'list', 'Druid Ranger Sorcerer Wizard'),
    ('Conjure Tools', 2, 'list', 'Bard Ranger Wizard Artificer'),
    ('Feign Interest', 1, 'list', 'Wizard'),
    ('Insidious Rhythm', 1, 'list', 'Bard'),
    ("Leomund's Lamentable Belaborment", 6, 'list', 'Bard Sorcerer Wizard'),
    ('Pinky Swear', 2, 'list', 'Bard Paladin Wizard'),
    ('Quick Clothier', 1, 'list', 'Bard Wizard Artificer'),
    ('Searing Orb', 2, 'extension', 'Cleric Paladin'),
    ('Sticks to Snakes', 4, 'list', 'Cleric Druid Ranger'),
    ('Tortoise Shell', 2, 'extension', 'Druid Ranger Artificer'),
    ('Void Star', 7, 'extension', 'Warlock Wizard'),
]


def raw(ref):
    data = (ROOT / ref['path']).read_bytes()
    assert hashlib.sha256(data).hexdigest() == ref['sha256']
    return pointer(json.loads(data), ref['pointer'])


def make_locator(folder):
    """Small read-only-in-use catalog with real public print rows and hashes."""
    file = folder / 'resource-index.sqlite3'
    data = (ROOT / MIRROR).read_bytes()
    with closing(sqlite3.connect(file)) as db, db:
        db.executescript(SCHEMA)
        db.execute('INSERT INTO publication VALUES (?, ?, ?, ?)', (DROPS, 'native', 'D&D Beyond Drops', 1))
        db.execute('INSERT INTO input_file VALUES (?, ?, ?, ?)', (MIRROR, digest(data), None, 'partner'))
        for i, r in enumerate(json.loads(data)['spell']):
            loc = f'/spell/{i}'
            db.execute('INSERT INTO resource VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                       (resource_id('spell', DROPS, r['name']), 'spell', DROPS, r['name'], '', 'choice',
                        'actor', '', MIRROR+'#'+loc, digest(r), MIRROR, loc, r['page'], '{}'))
    (folder / 'resource-manifest.json').write_text(json.dumps({'files': {file.name: digest(file.read_bytes())}}))


PARTY = r'''
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [dir,...picks]=process.argv.slice(1);
const load=name=>import(pathToFileURL(`${dir}/adventure/${name}.mjs`));
const {openParty}=await load('party_source');
const {Dice}=await load('native');
const {createInformationState,createInformationResolver}=await load('information');
const inventory={read:()=>({revision:1,canSpeak:true}), allows:()=>true,
  artificerFocus:()=>({held:true,uid:"Thieves' Tools|XPHB"})};
const party=openParty({members:picks.map(pick=>({id:pick.split(':')[0],pick,inventory,lastLongRestFinished:null})),
  clock:()=>0,dice:new Dice(13),createInformationState,
  bindInformation:state=>createInformationResolver({state,adapters:{now:()=>0}})});
const [artificer,druid]=party.actors;
assert.equal(artificer.actor.w,druid.actor.w);
for(const [a,spell] of [[artificer,'Conjure Tools'],[druid,'Tortoise Shell']]){
  const slotBefore=a.actor.slots.slice(), s=a.io.snapshot();
  const canonical=JSON.stringify(['class-list','prepared',spell]);
  const request={actorId:a.id,claim:{grantId:JSON.stringify([a.id,a.selection,canonical]),spell,route:'slot'}};
  assert.deepEqual(a.io.enumerate(request,s),[]);
  assert.deepEqual(a.actor.slots,slotBefore);
  assert([...party.gaps].map(JSON.parse).some(g=>g.actorId===a.id && g.basis==='class-list'));
}
const g=artificer.sourceInventory.find(r=>r.basis==='class-list' && r.resource==='Cure Wounds');
const request={actorId:artificer.id,claim:{grantId:g.grantId,spell:g.resource,route:'slot'}};
const before=artificer.actor.slots.slice(), s=artificer.io.snapshot();
const [quote]=artificer.io.enumerate(request,s);
assert.equal(quote.cost.ruleRef.name,'Spellcasting');
assert.equal(artificer.io.commit(request,{...quote,expectedVersion:s.version}),true);
assert.deepEqual(artificer.actor.slots,before.map((n,i)=>n-Number(i+1===quote.cost.slotRank)));
assert.equal(party.attestSources().rankEligible,false);
'''


class SourceExtensionTests(unittest.TestCase):
    def test_actual_selected_prints_and_class_rules(self):
        public = AccessSources()
        model = spell_data()
        [admitted] = [row for row in admitted_files() if row[0] == ROOT/MIRROR]
        self.assertIn(DROPS, admitted[2])
        self.assertEqual({n for n, (r, _) in model.items() if r['source'] == DROPS}, {r[0] for r in PRINTS})
        for i, (name, rank, lane, names) in enumerate(PRINTS):
            chosen = model[name]
            r = chosen[0]
            self.assertEqual(r['level'], rank)
            for j, cls in enumerate(names.split()):
                cs = 'EFA' if cls == 'Artificer' else 'XPHB'
                with self.subTest(name=name, owner=cls):
                    ref, m = public.list_member(r, cls, cs, chosen)
                    field = 'fromClassList' if lane == 'list' else 'fromClassListVariant'
                    self.assertEqual((ref['path'], ref['pointer']), (MIRROR, f'/spell/{i}/classes/{field}/{j}'))
                    row = {'name': cls, 'source': cs}
                    if lane == 'extension':
                        row['definedInSource'] = DROPS
                    self.assertEqual(raw(ref), row)
                    self.assertEqual(m['rule'], 'selected-public-print-'+lane)
                    self.assertEqual(m.get('definedInSource'), row.get('definedInSource'))
                    self.assertEqual(raw(m['publisherRef'])['authors'], ['D&D Beyond'])
                    self.assertEqual(raw(m['listConventionRef'])['name'], 'Class Spell Lists')
                    f = raw(m['classRuleRef'])
                    self.assertEqual((f['className'], f['classSource'], f['level']), (cls, cs, 1))
                    self.assertEqual(f['name'], 'Pact Magic' if cls == 'Warlock' else 'Spellcasting')
                    self.assertEqual(public.list_member(r, cls, 'TCE' if cls == 'Artificer' else 'PHB', chosen),
                                     (None, None))

    def test_no_owner_union_replacement_or_unreviewed_publication(self):
        s = AccessSources()
        r, owners = spell_data()['Conjure Tools']
        altered = {**r, 'entries': ['Not the selected printing']}
        legacy = {**r, 'source': 'PHB'}
        for rec, cls, cs, model in (
            (r, 'Artificer', 'XPHB', (r, owners)),
            (r, 'Paladin', 'XPHB', (r, owners | {'Paladin'})),
            (r, 'Artificer', 'EFA', None),
            (r, 'Artificer', 'EFA', (r, {'Wizard'})),
            (r, 'Artificer', 'EFA', (legacy, owners)),
            (r, 'Artificer', 'EFA', (altered, owners)),
            (altered, 'Artificer', 'EFA', (altered, owners)),
        ):
            self.assertEqual(s.list_member(rec, cls, cs, model), (None, None))
        for field, val in [('reprintedAs', ['Conjure Tools|XPHB']), ('isReprinted', True), ('source', 'UnknownSupplement')]:
            rec = {**r, field: val}
            self.assertEqual(s.list_member(rec, 'Artificer', 'EFA', (rec, owners)), (None, None))
        # Changing the pinned file is not a way to enable the same local table.
        from strength.adventure.source_extensions import reviewed_sources
        review = deepcopy(reviewed_sources())
        review['publication']['sha256'] = '0'*64
        with patch('strength.adventure.source_extensions.reviewed_sources', return_value=review):
            self.assertEqual(s.list_member(r, 'Artificer', 'EFA', (r, owners)), (None, None))

    def test_preserve_official_print_and_source_extension_guards(self):
        s = AccessSources()
        def spell(name, src):
            return s.rows(f'{DATA}/spells/spells-{src.lower()}.json', 'spell')[name, src][0][0]
        new = spell('Aid', 'XPHB')
        ref, m = s.list_member(new, 'Bard', 'XPHB', spell_data()['Aid'])
        self.assertEqual(m['rule'], 'exact')
        self.assertEqual(raw(ref), {'name': 'Bard', 'source': 'XPHB'})
        old = spell('Aid', 'PHB')
        self.assertIn('Aid|XPHB', old['reprintedAs'])
        self.assertEqual(s.list_member(old, 'Bard', 'XPHB', (old, {'Bard'})), (None, None))
        self.assertIsNone(s.source_extension(old, 'Bard', 'PHB'))  # TCE, not the spell's own source.
        xge = spell_data()['Absorb Elements']
        ref, m = s.list_member(xge[0], 'Wizard', 'XPHB', xge)
        self.assertEqual(m['rule'], 'selected-source-extension')
        self.assertEqual(raw(ref), {'name': 'Wizard', 'source': 'XPHB', 'definedInSource': 'XGE'})
        self.assertEqual(s.list_member(xge[0], 'Cleric', 'XPHB', xge), (None, None))

    def test_live_projection_joins_prints_without_acquiring_them(self):
        with TemporaryDirectory() as work:
            index = Path(work)
            make_locator(index)
            for cls, level, present, absent, lane in (
                ('Artificer', 5, {'Conjure Tools', 'Quick Clothier', 'Tortoise Shell'}, {'Pinky Swear'}, 'class-list'),
                ('Wizard', 1, {'Feign Interest', 'Buzzing Bee', 'Quick Clothier'}, {'Astral Flood', 'Tortoise Shell'}, 'elective'),
                ('Bard', 9, {'Pinky Swear', 'Astral Flood'}, {'Feign Interest', "Leomund's Lamentable Belaborment"}, 'elective'),
                ('Bard', 11, {'Feign Interest', 'Tortoise Shell', "Leomund's Lamentable Belaborment"}, {'Void Star'}, 'elective'),
            ):
                with self.subTest(cls=cls, level=level):
                    before = inputs.produce(cls, level)
                    packet = source_access.build(cls, level, index=index)
                    self.assertEqual(packet['input_sha256'], source_access.stamp(before))
                    manifest = {r['sourceId']:r for r in packet['sources']}
                    for row, p in zip(packet['profiles'], before['profiles'], strict=True):
                        self.assertEqual(row['weight'], p['weight'])
                        for a, build in zip(row['alternatives'], p['alternatives'], strict=True):
                            self.assertEqual(a['profile_sha256'], source_access.stamp(build))
                            self.assertTrue(present <= a['inventory'].keys())
                            self.assertFalse(absent & a['inventory'].keys())
                            self.assertFalse(present.intersection(a['selectedBuild']['selected'], build['known']))
                            self.assertFalse(present.intersection(a['representedSpellbook']))
                            self.assertFalse(any(g.get('resource') in present and g['basis']=='class-list' for g in a['gaps']))
                            if cls == 'Bard':
                                self.assertEqual(a['learnedSlots'], sorted(set(build['known']) & set(build['releasable'])))
                            for name in present:
                                m = a['membershipEvidence'][name]
                                self.assertEqual(m['spellRef'], a['prints'][name]['sourceRef'])
                                self.assertEqual(m['membershipRef'], a['inventory'][name])
                                self.assertEqual(raw(m['spellRef']), spell_data()[name][0])
                                self.assertEqual(raw(m['listClassRef'])['name'], m['owner'])
                                for key in ('membershipRef','spellRef','classRuleRef','publisherRef','listClassRef','listConventionRef'):
                                    ref = m[key]
                                    self.assertEqual(ref, manifest[ref['sourceId']])
                                [g] = [g for g in a['planner']['grants'] if g['resource'] == name]
                                self.assertEqual(g['sourceRef'], m['membershipRef'])
                                self.assertEqual(a['grantBasis'][g['id']], lane)
                                self.assertEqual(g['acquisition'], 'eligible' if lane == 'elective' else 'class-list')
                            if cls == 'Bard' and level == 11:
                                self.assertEqual(a['membershipEvidence']['Feign Interest']['owner'], 'Wizard')
                                self.assertEqual(a['membershipEvidence']['Tortoise Shell']['owner'], 'Druid')

    def test_cold_party_without_catalog_keeps_drops_unsupported_and_slot_costs(self):
        picks = ['Artificer:5:0:0:0:0', 'Druid:5:0:0:0:0']
        with TemporaryDirectory() as work:
            command = [sys.executable, '-m', 'strength.adventure.party_edition', '--work', work]
            for pick in picks:
                command.extend(('--pick', pick))
            edition = subprocess.check_output(command, cwd=ROOT, text=True, env={**os.environ,
                'DND5R_SOURCE_ONLY_ROSTER':'1', 'PYTHONDONTWRITEBYTECODE':'1'}).strip()
            subprocess.run(['node', '--v8-pool-size=1', '--input-type=module', '-e', PARTY, edition, *picks],
                           cwd=ROOT, check=True)


if __name__ == '__main__':
    unittest.main()
