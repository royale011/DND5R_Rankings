"""Source-authenticated Wizard 18–20 spell growth and native feature lifetimes."""
import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from strength.adventure import inputs, source_access, party_edition, wizard_growth
from strength.adventure.live_pilot import ROOT, tree

FIXTURE=json.loads((ROOT/'tests/fixtures/wizard_high_growth.json').read_text())
CANTRIPS=['Fire Bolt|XPHB','Light|XPHB','Mage Hand|XPHB','Ray of Frost|XPHB','Message|XPHB']


def choices(level, independent=(), *, components=False, reaction=False, overlap=False, unbound=False):
    mastery=['Magic Missile|XPHB','Arcane Lock|XPHB' if components else 'Scorching Ray|XPHB']
    signature=['Fireball|XPHB','Counterspell|XPHB' if reaction else 'Glyph of Warding|XPHB']
    if overlap:mastery=['Chromatic Orb|XPHB','Shatter|XPHB']
    if unbound:mastery=['Magic Missile|XPHB','Borrowed Knowledge|SCC']
    always=set(independent)|{u.split('|')[0] for u in mastery}
    if level==20:always.update(u.split('|')[0] for u in signature)
    growth=copy.deepcopy(FIXTURE['growth'][:level])
    if overlap:growth[3][0]='Shatter|XPHB' # spends a real level-4 book choice
    if unbound:growth[17][1]='Borrowed Knowledge|SCC'
    prepared=[u.split('|')[0] for row in growth for u in row if u.split('|')[0] not in always][:{18:23,19:24,20:25}[level]]
    result={'growth':growth,'prepared':prepared,'mastery':mastery}
    if level==20:result['signature']=signature
    return result


class HighGrowthSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ['DND5R_SOURCE_ONLY_ROSTER']='1'
        cls.parents={};cls.branches={}
        for level in [18,19,20]:
            packet=inputs.produce('Wizard',level);projection=source_access.build('Wizard',level)
            joined=party_edition.join(f'Wizard:{level}:0:0:0:0',packet,projection)
            cls.parents[level]=(packet,projection,joined)
            cls.branches[level]=wizard_growth.select_base(packet,0,0)
        packet,projection,_=cls.parents[20]
        cls.adept_family=next(i for i,row in enumerate(projection['profiles']) if
            'evocation-adept-always' in row['alternatives'][0]['grantBasis'].values())
        cls.adept_parent=party_edition.join(f'Wizard:20:0:0:{cls.adept_family}:0',packet,projection)
        cls.independent={g['resource'] for g in cls.adept_parent['access']['planner']['grants'] if
            cls.adept_parent['access']['grantBasis'][g['id']]=='evocation-adept-always'}
        cls.adept=staticmethod(wizard_growth.select_base(packet,cls.adept_family,0))

    def test_complete_parent_and_chronological_book_are_preserved(self):
        for level,branch in self.branches.items():
            packet,projection,parent=self.parents[level];before=source_access.stamp(packet)
            result=branch(**choices(level));child=result['sourcePacket'];a=result['access']
            self.assertEqual(child['parent']['inputSha256'],before)
            self.assertEqual(child['parent']['projectionSha256'],source_access.stamp(projection))
            self.assertEqual(child['parent']['profileSha256'],source_access.stamp(parent['profile']))
            self.assertEqual(child['parent']['accessSha256'],source_access.stamp(parent['access']))
            self.assertEqual(child['parent']['cardWitness'],parent['access']['cardWitness'])
            self.assertEqual(len(a['representedSpellbook']),6+2*(level-1));self.assertEqual(len(child['journal']),level)
            self.assertEqual(len(a['planner']['profile']['known']),{18:23,19:24,20:25}[level])
            self.assertIsNone(a['cardWitness']);self.assertEqual(source_access.stamp(packet),before)
            self.assertEqual(result['accessSha256'],source_access.stamp(a));self.assertEqual(result['sourcePacketSha256'],source_access.stamp(child))
            mutable={'known','releasable','ritual','longBook','shortBook','flex','taskPermissions','mastery','free'}
            for key,value in parent['profile'].items():
                if key not in mutable:self.assertEqual(child['profile'][key],list(value) if key=='slots' else value,key)
            self.assertEqual(child['highFeatures']['choices']['mastery'][1]['bookAcquiredAt'],18)

    def test_mastery_requires_action_but_signature_allows_reaction_and_long_time(self):
        branch=self.branches[20]
        for uid in ['Shield|XPHB','Misty Step|XPHB']:
            request=choices(20);request['mastery'][0 if uid.startswith('Shield') else 1]=uid
            with self.assertRaisesRegex(ValueError,'Action'):branch(**request)
        r=branch(**choices(20,reaction=True));self.assertIn('Counterspell',r['sourcePacket']['profile']['free'])
        r=branch(**choices(20));glyph=next(x for x in r['sourcePacket']['highFeatures']['choices']['signature'] if x['resource']=='Glyph of Warding')
        self.assertEqual(glyph['time'],[{'number':1,'unit':'hour'}])
        r=branch(**choices(20,unbound=True));self.assertIn('Borrowed Knowledge',r['access']['representedSpellbook'])

    def test_high_choices_do_not_backdate_later_book_acquisitions_or_create_slots(self):
        branch=self.branches[20]
        bad=[]
        x=choices(20);x['mastery'][1]='See Invisibility|XPHB';bad.append(x) # learned only at 20
        x=choices(20);x['mastery']=['Magic Missile|XPHB']*2;bad.append(x)
        x=choices(20);x['mastery']=['Magic Missile|XPHB','Chromatic Orb|XPHB'];bad.append(x)
        x=choices(20);x['signature']=['Fireball|XPHB']*2;bad.append(x)
        x=choices(20);x['signature'][1]='Shatter|XPHB';bad.append(x)
        x=choices(20);x['signature'][1]='Web|XPHB';bad.append(x)
        x=choices(20);x['mastery'][0]={'uid':'Magic Missile|XPHB'};bad.append(x)
        for request in bad:
            with self.subTest(request=request),self.assertRaises(ValueError):branch(**request)
        for level in [18,19]:
            x=choices(level);x['signature']=['Fireball|XPHB','Counterspell|XPHB']
            with self.assertRaisesRegex(ValueError,'before Wizard 20'):self.branches[level](**x)

    def test_independent_feat_always_prepared_and_growth_cost_survive_overlap(self):
        request=choices(20,self.independent,overlap=True);r=self.adept(**request);a=r['access'];p=r['sourcePacket']['profile']
        self.assertIn('Chromatic Orb',self.independent);self.assertIn('Fireball',self.independent)
        self.assertEqual(set(a['wizardHigh']['independentAlways']),self.independent)
        retained=[g for g in a['planner']['grants'] if a['grantBasis'][g['id']]=='evocation-adept-always']
        original=[g for g in self.adept_parent['access']['planner']['grants'] if self.adept_parent['access']['grantBasis'][g['id']]=='evocation-adept-always']
        self.assertEqual(retained,original);self.assertEqual(a['featureEvidence'],self.adept_parent['access']['featureEvidence'])
        self.assertEqual(len(a['representedSpellbook']),44);self.assertEqual(p['prepCapacity'],25)
        self.assertEqual(set(p['known']),set(request['prepared'])|set(a['planner']['alwaysPrepared']))
        x=copy.deepcopy(request);x['growth'][1][1]='Identify|XPHB'
        with self.assertRaisesRegex(ValueError,'actual book'):self.adept(**x) # feat does not supply a book position
        x=copy.deepcopy(request);x['growth'][5][0]='Haste|XPHB'
        with self.assertRaisesRegex(ValueError,'actual book'):self.adept(**x) # same for Signature's feat overlap


class HighGrowthCold(unittest.TestCase):
    def test_default_card_is_not_rewritten_into_a_new_high_choice_branch(self):
        pick='Wizard:20:0:0:0:0';packet=inputs.produce('Wizard',20);projection=source_access.build('Wizard',20)
        original=party_edition.join(pick,packet,projection)
        with tempfile.TemporaryDirectory() as work:
            out=party_edition.build(work,[pick]);sel=json.loads((out/'packet.json').read_bytes())['selections'][pick]
            self.assertEqual(sel['profile'],json.loads(party_edition.encode(original['profile'])))
            self.assertEqual(sel['access'],json.loads(party_edition.encode(original['access'])))
            self.assertNotIn('wizardHigh',sel)
            self.assertTrue(any(g['reason']=='no transaction binding: free-use' for g in sel['bindingGaps']))

    def test_real_source_feature_payments_replacements_and_recovery(self):
        os.environ['DND5R_SOURCE_ONLY_ROSTER']='1'
        packet=inputs.produce('Wizard',20);projection=source_access.build('Wizard',20)
        family=next(i for i,row in enumerate(projection['profiles']) if 'evocation-adept-always' in row['alternatives'][0]['grantBasis'].values())
        parent=party_edition.join(f'Wizard:20:0:0:{family}:0',packet,projection)
        independent={g['resource'] for g in parent['access']['planner']['grants'] if parent['access']['grantBasis'][g['id']]=='evocation-adept-always'}
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            cases=[('standard',[f'Wizard:{lv}:0:0:0:0' for lv in [18,19,20]],None),
                   ('components',['Wizard:20:0:0:0:0'],None),
                   ('overlap',[f'Wizard:20:0:0:{family}:0'],independent),
                   ('reaction',['Wizard:20:0:0:0:0'],None),
                   ('focus',['Wizard:20:0:0:0:0'],None),
                   ('unbound',['Wizard:20:0:0:0:0'],None)]
            for mode,picks,extra in cases:
                specs={pick:choices(int(pick.split(':')[1]),extra or (),components=mode=='components',reaction=mode=='reaction',overlap=mode=='overlap',unbound=mode=='unbound') for pick in picks}
                out=party_edition.build(root/mode,picks,growth_choices=specs,cantrip_choices={pick:CANTRIPS for pick in picks})
                frozen=tree(out);payload=json.loads((out/'packet.json').read_bytes())
                for pick in picks:
                    sel=payload['selections'][pick]
                    self.assertIn('wizardHigh',sel);self.assertEqual(sel['wizardHigh']['sourceId'],sel['sourceId'])
                    self.assertEqual(len(sel['profile']['mastery']),2)
                    self.assertTrue(all(g['acquisition']=='eligible' for g in sel['wizardHigh']['grants']))
                subprocess.run(['node','tests/adventure_wizard_high.mjs',str(out),mode,'' if mode=='standard' else picks[-1]],cwd=ROOT,check=True,timeout=90)
                self.assertEqual(tree(out),frozen)


if __name__=='__main__':unittest.main()
