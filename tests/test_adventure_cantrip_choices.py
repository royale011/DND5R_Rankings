"""Whole initial cantrip lanes on fresh cold alternatives, not legacy vacancies."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from strength.adventure import cantrip_choices, inputs, party_edition as party, source_access
from test_adventure_wizard_growth import GROWTH, PREP

ROOT = Path(__file__).resolve().parents[1]
stamp = source_access.stamp


def uids(*names):
    return [n+'|XPHB' for n in names]


class CantripChoices(unittest.TestCase):
    def test_reject_invalid_whole_selection(self):
        inp = inputs.produce('Wizard', 1)
        projection = source_access.build('Wizard', 1)
        pick = 'Wizard:1:0:0:0:0'
        sel = party.join(pick, inp, projection)
        choices = uids('Fire Bolt', 'Message', 'Light')
        for bad in (choices[:2], choices+uids('Shocking Grasp'), ['Fire Bolt|PHB', *choices[1:]],
                    ['fire bolt|XPHB', *choices[1:]], uids('Guidance', 'Light', 'Message'),
                    uids('Magic Missile', 'Message', 'Light'), ['Light|XPHB']*3,
                    {'profile': sel['profile']}, [sel['access']['classRef'], *choices[1:]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                cantrip_choices._derive(pick, sel, inp, projection, bad)
        with tempfile.TemporaryDirectory() as work, self.assertRaisesRegex(ValueError, 'exact selected picks'):
            party.build(work, [pick], cantrip_choices={'Wizard:4:0:0:0:0': choices})
        # A missing origin on a represented name cannot be silently replaced.
        p = dict(sel['profile'], known=[*sel['profile']['known'], 'Mage Hand'])
        with self.assertRaisesRegex(ValueError, 'origin.*Mage Hand'):
            cantrip_choices._derive(pick, dict(sel, profile=p), inp, projection, choices)
        self.assertEqual(sel['access']['profile_sha256'], stamp(sel['profile']))

    def test_tinkers_magic_is_not_an_artificer_class_list_position(self):
        inp = inputs.produce('Artificer', 1)
        proj = source_access.build('Artificer', 1)
        pick = 'Artificer:1:0:0:0:0'
        sel = party.join(pick, inp, proj)
        self.assertNotIn('Mending', sel['access']['membershipEvidence'])
        with self.assertRaisesRegex(ValueError, 'base class membership for Mending'):
            cantrip_choices._derive(pick, sel, inp, proj, uids('Fire Bolt', 'Mending'))
        # Mending neither fills a mandatory choice nor expands the column.
        for bad in (uids('Fire Bolt'), uids('Fire Bolt','Message','Light')):
            with self.assertRaisesRegex(ValueError, 'exactly 2'):
                cantrip_choices._derive(pick, sel, inp, proj, bad)
        s, refs = cantrip_choices._derive(pick, sel, inp, proj, uids('Fire Bolt', 'Message'))
        child = s['sourcePacket']
        self.assertEqual(s['access']['classCantrips'], ['Fire Bolt', 'Message'])
        self.assertEqual(len(child['journal']), child['rules']['capacity'])
        self.assertTrue(s['profile']['taskPermissions']['mending'])
        origin = child['independentOrigins']['Mending']
        self.assertEqual(origin['uid'], 'Mending|XPHB')
        self.assertFalse(origin['castingBound'])
        self.assertIn(origin['featureRef'], refs)
        raw = party.read_ref(origin['featureRef'])
        self.assertEqual((raw['className'], raw['source'], raw['name'], raw['level']),
                         ('Artificer', 'EFA', "Tinker's Magic", 1))
        self.assertEqual(raw['entries'][0], 'You know the {@spell Mending|XPHB} cantrip.')
        self.assertFalse(any(g['resource']=='Mending' and g['acquisition']=='acquired'
                             for g in s['access']['planner']['grants']))

    def test_paid_bard_keeps_independent_names(self):
        inp = inputs.produce('Bard', 10, paid=True)
        proj = source_access.build('Bard', 10, paid=True)
        pick = 'Bard:10:0:0:0:0'
        sel = party.join(pick, inp, proj)
        choices = uids('Vicious Mockery', 'Message', 'Mage Hand', 'Dancing Lights')
        # Magical Secrets cannot even admit a foreign cantrip into this
        # list. The independent paid cantrips below still have their source.
        self.assertNotIn('Fire Bolt', sel['access']['membershipEvidence'])
        self.assertIn('Vicious Mockery', sel['access']['membershipEvidence'])
        with self.assertRaisesRegex(ValueError, 'base class membership'):
            cantrip_choices._derive(pick, sel, inp, proj, [*choices[:3], 'Fire Bolt|XPHB'])
        s,_ = cantrip_choices._derive(pick, sel, inp, proj, choices)
        self.assertEqual(s['profile']['paidFeat'], 'Fey Pact')
        self.assertTrue(s['profile']['taskPermissions']['guidance'])
        self.assertTrue({'Guidance','Druidcraft'} <= set(s['profile']['known']) - set(s['access']['classCantrips']))
        self.assertEqual(s['access']['planner']['grants'][:-4],sel['access']['planner']['grants'])
        self.assertEqual(s['access']['planner']['profile'],sel['access']['planner']['profile'])

    def test_cold_cli_composed_and_fixed(self):
        proj = source_access.build('Wizard', 9, window=2, stock=1)
        inp = inputs.produce('Wizard', 9, window=2, stock=1)
        family = next(i for i,r in enumerate(proj['profiles']) if r['alternatives'][0]['featureEvidence'])
        wizard = f'Wizard:9:2:1:{family}:0'
        fixed = 'Wizard:9:2:1:0:0'
        parent = party.join(wizard, inp, proj)
        choices = {wizard: uids('Fire Bolt', 'Message', 'Blade Ward', 'Dancing Lights'),
                   'Cleric:1:0:0:0:0': uids('Sacred Flame', 'Light', 'Resistance'),
                   'Warlock:1:0:0:0:0': uids('Eldritch Blast', 'Mind Sliver'),
                   'Artificer:1:0:0:0:0': uids('Fire Bolt', 'Message')}
        with tempfile.TemporaryDirectory() as work:
            cp,gp = (Path(work)/n for n in ('cantrips.json','growth.json'))
            cp.write_text(json.dumps(choices))
            gp.write_text(json.dumps({wizard:dict(growth=GROWTH,prepared=PREP)}))
            cmd = [sys.executable, '-m', 'strength.adventure.party_edition', '--work', work,
                   '--cantrip-choices', str(cp), '--growth-choices', str(gp)]
            for pick in [*choices, fixed]:
                cmd.extend(('--pick',pick))
            edition = subprocess.check_output(cmd,cwd=ROOT,text=True).strip()
            packet = json.loads((Path(edition)/'packet.json').read_bytes())
            art = packet['selections']['Artificer:1:0:0:0:0']['sourcePacket']
            self.assertIn(art['independentOrigins']['Mending']['featureRef'], packet['sources'])
            lock = packet['selections']['Warlock:1:0:0:0:0']
            self.assertNotIn('Guidance', lock['sourcePacket']['independentOrigins'])
            self.assertTrue(any(g['basis']=='legacy-task-permission' and g['resource']=='Guidance'
                                for g in lock['access']['gaps']))
            self.assertFalse(any(g['resource']=='Guidance' and g['acquisition']=='acquired'
                                 for g in lock['access']['planner']['grants']))
            for pick,opts in choices.items():
                s = packet['selections'][pick]
                child,a = s['sourcePacket'],s['access']
                self.assertEqual(stamp(child),s['inputSha256'])
                self.assertEqual(stamp(a),s['projectionSha256'])
                self.assertEqual(s['pointer'],'/profile')
                self.assertEqual(s['accessPointer'],'')
                self.assertEqual(s['sourceId'],f"{child['edition']}:{stamp(child)}#/profile")
                self.assertEqual(s['profile'],child['profile'])
                self.assertEqual(stamp(s['profile']),a['profile_sha256'])
                self.assertEqual(a['input_sha256'],stamp(child))
                self.assertEqual(child['parent']['pick'],pick)
                self.assertEqual(child['familyWeight'],s['familyWeight'])
                self.assertEqual(child['parent']['familyWeight'],s['familyWeight'])
                rules = child['rules']
                self.assertEqual(party.read_ref(rules['progressionRef']),len(opts))
                self.assertEqual(party.read_ref(rules['tableRef']),len(opts))
                self.assertEqual(party.read_ref(rules['sectionRef'])['name'],'Cantrips')
                self.assertEqual(party.read_ref(rules['featureRef'])['name'], 'Pact Magic' if pick.startswith('Warlock') else 'Spellcasting')
                self.assertEqual(sorted(opts),[r['uid'] for r in child['journal']])
                for r in child['journal']:
                    m = r['membershipEvidence']
                    for ref in (rules['sectionRef'],rules['tableRef'],rules['featureRef'],m['spellRef'],m['membershipRef']):
                        self.assertIn(ref,packet['sources'])
                    raw = party.read_ref(m['spellRef'])
                    self.assertEqual(raw['name']+'|'+raw['source'],r['uid'])
                    self.assertEqual(raw['level'],0)
                    self.assertEqual(s['rules'][r['grantId']]['families'],['cantrip'])
            s = packet['selections'][wizard]
            growth = s['sourcePacket']['parent']
            self.assertEqual(growth['pointer'],'/profile')
            self.assertEqual(growth['inputSha256'],stamp(growth['sourcePacket']))
            self.assertEqual(growth['projectionSha256'],stamp(growth['access']))
            self.assertEqual(growth['accessSha256'],growth['projectionSha256'])
            self.assertEqual(growth['sourcePacket']['parent']['inputSha256'],stamp(inp))
            self.assertEqual(growth['sourcePacket']['parent']['projectionSha256'],stamp(proj))
            self.assertEqual(growth['sourcePacket']['parent']['profileSha256'],stamp(parent['profile']))
            self.assertEqual(s['familyWeight'],parent['familyWeight'])
            self.assertEqual(growth['sourcePacket']['ordinaryPrepared'],sorted(PREP))
            self.assertEqual([[r['uid'] for r in level['spells']] for level in growth['sourcePacket']['journal']],GROWTH)
            for k in ('occupancy','representedSpellbook','featureEvidence'):
                self.assertEqual(s['access'][k],growth['access'][k])
            for k in ('profile','alwaysPrepared'):
                self.assertEqual(s['access']['planner'][k],growth['access']['planner'][k])
            self.assertTrue(s['access']['planner']['alwaysPrepared'])
            for k,v in growth['sourcePacket']['profile'].items():
                if k not in ('known','taskPermissions'):
                    self.assertEqual(v,s['profile'][k],k)
            self.assertEqual(packet['selections'][fixed]['access'],party.join(fixed,inp,proj)['access'])
            subprocess.run(['node','tests/adventure_cantrip_choices.mjs',edition,*choices,fixed],cwd=ROOT,check=True)


if __name__ == '__main__':
    unittest.main()
