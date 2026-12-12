"""Publication grant audit: real RAW with explicitly labelled selection fixtures."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

from strength.adventure import inputs, source_access, supplemental_grants as grants
from strength.adventure.access_evidence import ROOT, pathref
from strength.adventure.card_evidence import AccessSources, signature
from strength.adventure.source_inheritance import Record


class FixtureSources(AccessSources):
    """Only replaces subject lookup normally supplied by the upstream catalog."""
    def subject(self, subject):
        return Record(*self.at(subject.path, subject.pointer))


class AuditFixture:
    """Synthetic profile and receipt inputs; granting rules are real public objects."""
    def __init__(self, cls, level, pointer, *, known, always=(), branch='', times=()):
        path = f'5etools-src/data/class/class-{cls.lower()}.json'
        self.public = FixtureSources()
        raw, sub_ref = self.public.at(path, pointer)
        _, base_ref = self.public.class_entry(cls, raw['classSource'])
        self.ident = f'{cls}/{raw["name"]}/{raw["source"]}'
        subject = SimpleNamespace(cls=cls, name=raw['name'], source=raw['source'], path=path,
                                  pointer=pointer, base=False, mapped=False)
        base = SimpleNamespace(path=path, pointer=base_ref['pointer'])
        self.modules = ({self.ident: subject},)
        self.profile = dict(cls=cls, level=level, short=raw['shortName'], known=list(known), releasable=[],
                            evocation=bool(times), publication=dict(source=subject.source, form=subject.name,
                                                                  loadout='fixture-mode', feat='', chassis={}))
        self.packet = dict(identity=self.ident, level=level, variant='same',
                           profiles=[dict(weight=1, alternatives=[self.profile])])
        self.witness = object.__new__(grants.PublicationWitnesses)
        self.witness.raw_ref = pathref(ROOT/'docs/work-notes/published-coverage/prepare.py', 'raw_profile')
        self.witness.pack_ref = pathref(ROOT/'strength/resources/cold_cards.py', 'options:pack')
        self.witness.normal_ref = pathref(ROOT/'docs/work-notes/published-coverage/prepare.py', 'normal')
        self.sheet = {key: [] for key in grants.SHEET_FIELDS}
        self.sheet.update(always=list(always), producer=self.witness.raw_ref, branch=branch, mode='fixture-mode',
                          related=False, invest=True)
        self.histories = [dict(acquiredAt=t, variant=f'侦察卡塑能{t}', occupiedAt4=False, otherFeat='',
                               inheritedEvocation=bool(t), normalProfileSha256=source_access.stamp({'fixtureAt': t}))
                          for t in (times or [0])]
        self.sync_proofs()
        self.book = {n: hit[0][0] for n in known if (hit := self.public.rows(
            '5etools-src/data/spells/spells-xphb.json', 'spell').get((n, 'XPHB')))}
        self.projection = dict(subjectRef=sub_ref, classRef=base_ref, family=0, alternative=0,
                               planner={'profile': {'known': []}, 'grants': []},
                               gaps=[dict(resource=n, basis='known') for n in known], prints={})
        self.sync_projection()
        cb = ModuleType('casting_book')
        cb.base_subject = lambda cls: base
        cb.branches = lambda _: tuple(g['name'] for g in raw.get('additionalSpells', ()) if 'name' in g) or ('',)
        cs = ModuleType('character_spells')
        cs.db = lambda key, related: self.book
        self.calls = {'casting_book': cb, 'character_spells': cs}

    def sync_proofs(self):
        self.witness.publication_final = {signature(self.profile): [(self.sheet, h) for h in self.histories]}

    def sync_projection(self):
        self.projection.update(profile_sha256=source_access.stamp(self.profile),
                               sheetWitness=dict(sha256=source_access.stamp(self.sheet), producer=self.sheet['producer']))

    def inspect(self):
        with patch.dict(sys.modules, self.calls):
            return grants.inspect_grants(self.public, self.packet, self.profile, self.projection, self.modules, self.witness)


class GrantTests(unittest.TestCase):
    def test_actual_frhof_feature_not_parent_or_list_and_not_all_automatically_owned(self):
        f = AuditFixture('Cleric', 4, '/subclass/42', known=('Command', 'Wall of Force', 'Arcane Eye'),
                         always=('Command', 'Arcane Eye'))
        before = deepcopy((f.packet, f.projection, f.sheet, f.histories, f.public.refs))
        out = f.inspect()
        self.assertEqual((f.packet, f.projection, f.sheet, f.histories, f.public.refs), before)
        self.assertEqual(len(out['confirmed']), 1)
        row, = out['confirmed']
        self.assertEqual((row['resource'], row['firstLevel'], row['basis']), ('Command', 3, 'subclass-prepared'))
        self.assertEqual(row['sourceRef']['pointer'], '/subclassFeature/154')
        self.assertIn('/entries/1/rows/0/1', row['proof']['rowRef']['pointer'])
        self.assertNotIn('Identify', {r['resource'] for r in out['confirmed']})
        self.assertTrue(any(g.get('resource') == 'Arcane Eye' and g.get('firstLevel') == 7 for g in out['unresolved']))
        self.assertTrue(any(g.get('resource') == 'Wall of Force' for g in out['unresolved']))
        row['proof']['rowRef']['pointer'] = '/changed'
        self.assertNotEqual(f.inspect(), out)
        self.assertEqual(json.loads(json.dumps(out, allow_nan=False)), out)

    def test_vestige_wrong_branch_not_covered_by_feat_or_neighboring_domain(self):
        f = AuditFixture('Warlock', 5, '/subclass/23', known=('Fireball', 'Bless', 'Death Ward'),
                         always=('Fireball', 'Bless', 'Death Ward'), branch='Light Domain', times=(4,))
        out = f.inspect()
        self.assertEqual({(r['resource'], r['basis']) for r in out['confirmed']},
                         {('Fireball', 'subclass-prepared'), ('Fireball', grants.BASIS)})
        detail = next(r for r in out['confirmed'] if r['basis'] == 'subclass-prepared')
        self.assertEqual(detail['sourceRef']['pointer'], '/subclassFeature/53')
        self.assertEqual(detail['proof']['domainRef']['pointer'], '/subclass/39')
        self.assertEqual(detail['firstLevel'], 5)
        f.sheet['branch'] = 'Life Domain'
        f.sync_projection()
        out = f.inspect()
        self.assertEqual({(r['resource'], r['basis']) for r in out['confirmed']},
                         {('Bless', 'subclass-prepared'), ('Fireball', grants.BASIS)})
        self.assertTrue(any(g.get('resource') == 'Death Ward' and g.get('firstLevel') == 7 for g in out['unresolved']))
        f.witness.publication_final[signature(f.profile)].append(({**f.sheet, 'branch': 'War Domain'}, f.histories[0]))
        self.assertEqual({r['basis'] for r in f.inspect()['confirmed']}, {grants.BASIS})

    def test_acquired_times_are_checked_independently_and_inactive_ring_stays_unresolved(self):
        names = ('Chromatic Orb', 'Shatter', 'Fireball', 'Vitriolic Sphere', 'Wall of Force')
        f = AuditFixture('Paladin', 9, '/subclass/22', known=names, times=(4, 8))
        out = f.inspect()
        rows = {r['resource']: r for r in out['confirmed']}
        self.assertEqual(set(rows), set(names[:3]))
        self.assertEqual(rows['Chromatic Orb']['firstLevels'], [4, 8])
        self.assertIsNone(rows['Chromatic Orb']['firstLevel'])
        self.assertEqual(rows['Shatter']['firstLevels'], [5, 8])
        proof = rows['Fireball']['proof']
        self.assertEqual(rows['Fireball']['firstLevel'], 9)
        self.assertEqual([h['acquiredAt'] for h in proof['histories']], [4, 8])
        self.assertNotEqual(*[h['opportunityRef'] for h in proof['histories']])
        self.assertEqual([h['slotRowRef']['pointer'].rsplit('/', 1)[-1] for h in proof['histories']], ['8', '8'])
        self.assertEqual({g['resource'] for g in out['unresolved'] if g['basis'] == grants.BASIS}, set(names[3:]))
        for wrong in (3, 5, 10, True):
            with self.subTest(wrong=wrong):
                f.histories[1].update(acquiredAt=wrong, variant=f'侦察卡塑能{wrong}')
                self.assertFalse(f.inspect()['confirmed'])
        f.histories[1].update(acquiredAt=8, variant='侦察卡塑能8')
        f.histories[0]['occupiedAt4'] = True
        self.assertFalse(f.inspect()['confirmed'])
        f.histories[0]['occupiedAt4'] = False
        f.witness.publication_final[signature(f.profile)].append(None)
        self.assertFalse(f.inspect()['confirmed'])

    def test_same_name_in_phb_or_foreign_source_pointer_is_not_confirmation(self):
        f = AuditFixture('Warlock', 5, '/subclass/23', known=('Fireball',), always=('Fireball',),
                         branch='Light Domain', times=(4,))
        spell = f.book['Fireball']
        f.book['Fireball'] = f.public.rows('5etools-src/data/spells/spells-phb.json', 'spell')['Fireball', 'PHB'][0][0]
        self.assertFalse(f.inspect()['confirmed'])
        f.book['Fireball'] = spell
        _, other = f.public.spell(f.public.rows('5etools-src/data/spells/spells-phb.json', 'spell')['Fireball', 'PHB'][0][0])
        f.projection['prints']['Fireball'] = dict(rank=3, source='XPHB', sourceRef=other)
        self.assertFalse(f.inspect()['confirmed'])
        f.projection['prints'].clear()
        f.projection['subjectRef'] = {**f.projection['subjectRef'], 'sha256': '0'*64}
        d = f.inspect()
        self.assertFalse(d['confirmed'])
        self.assertTrue(any(g['basis'] == 'binding' for g in d['unresolved']))
        self.assertNotIn('no domain', json.dumps(d))

    def test_inherited_class_feature_and_companion_are_not_equated(self):
        f = AuditFixture('Paladin', 5, '/subclass/22', known=('Find Steed', 'Shatter', 'Cure Wounds'))
        f.profile['publication']['chassis']['petSpells'] = ['Shatter']
        f.profile['publication']['conditionalSlot'] = ['Cure Wounds']
        f.sync_proofs()
        f.sync_projection()
        d = f.inspect()
        row, = d['confirmed']
        self.assertEqual((row['resource'], row['firstLevel'], row['basis']), ('Find Steed', 5, 'class-always'))
        self.assertTrue(any(g.get('resource') == 'Shatter' and 'companion' in g['reason'] for g in d['unresolved']))
        self.assertTrue(any(g.get('resource') == 'Cure Wounds' and 'conditional slot' in g['reason'] for g in d['unresolved']))
        f.modules[0][f.ident].mapped = 'Cleric/Fake Mapping/Fixture'
        self.assertEqual(f.inspect(), dict(confirmed=[], unresolved=[]))

    def test_wrong_alternative_and_typed_proof_are_rejected(self):
        f = AuditFixture('Cleric', 4, '/subclass/42', known=('Command',), always=('Command',))
        f.packet['profiles'][0]['alternatives'].append({**f.profile, 'known': ['Identify']})
        f.projection['alternative'] = 1
        self.assertFalse(f.inspect()['confirmed'])
        f.projection['alternative'] = 0
        f.projection['sheetWitness']['sha256'] = '0'*64
        self.assertFalse(f.inspect()['confirmed'])
        self.assertTrue(any(g['basis'] == 'sheet_data' for g in f.inspect()['unresolved']))
        f.sync_projection()
        f.sheet['related'] = True
        f.sync_projection()
        self.assertFalse(f.inspect()['confirmed'])

    def test_node_reads_diagnostics_but_no_grant_or_payment_port_is_exported(self):
        f = AuditFixture('Cleric', 4, '/subclass/42', known=('Command',), always=('Command',))
        subprocess.run(['node', '--v8-pool-size=1', '-e', """
          const assert = require('node:assert/strict');
          const data = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
          assert.deepEqual(Object.keys(data).sort(), ['confirmed', 'unresolved']);
          assert.equal(data.confirmed[0].resource, 'Command');
          assert.equal(data.confirmed[0].spellRef.visibility, 'public');
          assert.equal(data.confirmed[0].acquisition, undefined);
          assert.equal(data.confirmed[0].route, undefined);
        """], input=json.dumps(f.inspect()), text=True, check=True, cwd=ROOT)

    def test_live_publication_producer_and_parent_project(self):
        identity = 'Bard/College of Masks/ValdaPlayerPack2'
        with inputs.full_vocabulary() as modules:
            w = grants.PublicationWitnesses(identity, modules)
        packet = w.produce(inputs.produce, identity, 9)
        histories = []
        with inputs.full_vocabulary() as modules:
            public = AccessSources()
            for i, family in enumerate(packet['profiles']):
                for j, p in enumerate(family['alternatives']):
                    a = source_access.project(packet, p, i, j, modules, public, w)
                    before = deepcopy((p, a))
                    out = grants.inspect_grants(public, packet, p, a, modules, w)
                    self.assertEqual((p, a), before)
                    confirmed = [r for r in out['confirmed'] if r['basis'] == grants.BASIS]
                    self.assertTrue(all(r['resource'] in p['known'] for r in confirmed))
                    if p['evocation']:
                        histories.extend(r['proof']['histories'] for r in confirmed)
                    else:
                        self.assertFalse(confirmed)
        self.assertTrue(histories, 'no genuine feat selection crossed the actual producer boundary')


if __name__ == '__main__':
    unittest.main()
