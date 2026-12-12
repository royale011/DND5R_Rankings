"""Source-authenticated initial histories, not a free present-level reshuffle."""
from copy import deepcopy
from pathlib import Path
import unittest

from strength.adventure import inputs, party_edition, source_access
from strength.adventure.bard_growth import select_base, PREPARED

ROOT=Path(__file__).resolve().parents[1]
ADDS=[['Healing Word','Dissonant Whispers','Faerie Fire','Comprehend Languages'],
      ['Detect Magic'],['Suggestion'],['Invisibility'],['Hypnotic Pattern','Dispel Magic'],
      ["Leomund's Tiny Hut"],['Dimension Door'],['Polymorph'],['Greater Restoration','Synaptic Static'],
      ['Wall of Force'],['Mass Suggestion'],[],['Forcecage'],[],['Mind Blank'],[],['Foresight'],['Wish'],
      ['True Polymorph'],['Power Word Stun']]
SWAPS={10:('Comprehend Languages','Bless'),11:('Dissonant Whispers','Misty Step'),
       12:('Faerie Fire','Shield'),14:('Detect Magic','Spirit Guardians'),
       16:('Suggestion','Arcane Eye'),18:('Hypnotic Pattern','Counterspell'),20:('Invisibility','Mass Healing Word')}


def choices(level):
    growth=[];names=set()
    for lv,added in enumerate(ADDS[:level],1):
        change=[]
        if lv in SWAPS:
            old,new=SWAPS[lv];names.remove(old);names.add(new)
            change=[{'remove':old+'|XPHB','add':new+'|XPHB'}]
        names.update(added)
        growth.append({'bardLevel':lv,'add':[n+'|XPHB' for n in added],'replace':change})
    return dict(growth=growth,prepared=sorted(names))


class BardGrowth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packet=inputs.produce('Bard',10)
        cls.projection=source_access.build('Bard',10)
        cls.family=next(i for i,r in enumerate(cls.projection['profiles']) if r['alternatives'][0]['featureEvidence'])
        cls.pick=f'Bard:10:0:0:{cls.family}:0'
        cls.parent=party_edition.join(cls.pick,cls.packet,cls.projection)
        cls.branch=staticmethod(select_base(cls.packet,cls.family,0))

    def test_parent_prices_and_independent_grants_preserved(self):
        result=self.branch(**choices(10));child=result['sourcePacket'];a=result['access'];p=child['profile']
        self.assertEqual(child['parent']['pick'],self.pick)
        self.assertEqual(child['parent']['profileSha256'],source_access.stamp(self.parent['profile']))
        self.assertEqual(child['parent']['accessSha256'],source_access.stamp(self.parent['access']))
        self.assertEqual(child['familyWeight'],self.parent['familyWeight'])
        self.assertNotEqual(source_access.stamp(p),source_access.stamp(self.parent['profile']))
        for name,value in self.parent['profile'].items():
            if name not in ['known','releasable','taskPermissions']:
                self.assertEqual(p[name],list(value) if name=='slots' else value,name)
        self.assertEqual(p['taskPermissions'],self.parent['profile']['taskPermissions'])
        self.assertEqual(a['featureEvidence'],self.parent['access']['featureEvidence'])
        self.assertEqual(a['planner']['alwaysPrepared'],self.parent['access']['planner']['alwaysPrepared'])
        self.assertEqual(a['selectedBuild']['cantrips'],self.parent['access']['selectedBuild']['cantrips'])
        self.assertEqual(len(a['learnedSlots']),15)
        self.assertIn('Wall of Force',a['learnedSlots'])
        self.assertIn('Wall of Force',a['planner']['alwaysPrepared'])
        self.assertEqual(a['occupancy']['confirmedVacancies'],0,'overlap does not refund a paid learning position')
        old={g['id']:g for g in self.parent['access']['planner']['grants'] if self.parent['access']['grantBasis'][g['id']]!='paid-selection'}
        new={g['id']:g for g in a['planner']['grants'] if a['grantBasis'][g['id']]!='paid-selection'}
        self.assertEqual(new,old)
        self.assertEqual(a['planner']['profile']['releasable'],[])
        self.assertFalse(a['planner']['profile']['fullLongPreparation'])
        self.assertEqual(a['representedSpellbook'],[])
        self.assertIsNone(a['cardWitness'])
        self.assertEqual(source_access.stamp(child),result['sourcePacketSha256'])
        self.assertEqual(source_access.stamp(a),result['accessSha256'])
        self.assertEqual(result,self.branch(**choices(10)))

    def test_new_and_replacement_are_separate_and_can_choose_low_rank(self):
        data=choices(10);a=self.branch(**data)['sourcePacket']['journal'][-1]
        self.assertEqual((a['newAllowance'],a['replacementAllowance']),(1,1))
        self.assertEqual(a['added'][0]['rank'],5)
        self.assertEqual(a['replaced'][0]['chosen']['rank'],1)
        data['growth'][-1]['add']=['Bless|XPHB']
        data['growth'][-1]['replace']=[{'remove':'Comprehend Languages|XPHB','add':'Wall of Force|XPHB'}]
        b=self.branch(**data)['sourcePacket']['journal'][-1]
        self.assertEqual(b['added'][0]['rank'],1)
        self.assertEqual(b['replaced'][0]['chosen']['rank'],5)

    def test_reject_overquota_cross_source_and_invalid_history(self):
        cases=[]
        bad=choices(10);bad['growth'][9]['replace'].append({'remove':'Detect Magic|XPHB','add':'Misty Step|XPHB'});cases.append(bad)
        bad=choices(10);bad['growth'][8]['add'][0]='Shield|XPHB';cases.append(bad)
        bad=choices(10);bad['growth'][9]['replace'][0]['remove']='Shatter|XPHB';cases.append(bad)
        bad=choices(10);bad['growth'][9]['replace'][0]['remove']='Light|XPHB';cases.append(bad)
        bad=choices(10);bad['growth'][0]['add'][0]='Guidance|XPHB';cases.append(bad)
        bad=choices(10);bad['growth'][9]['add']=['Wish|XPHB'];cases.append(bad)
        bad=choices(10);bad['growth'][9]['add'].append('Misty Step|XPHB');cases.append(bad)
        bad=choices(10);bad['growth'][8]['bardLevel']=10;cases.append(bad)
        bad=choices(10);bad['growth'][0]['bardLevel']=True;cases.append(bad)
        bad=choices(10);bad['growth'][9]['add']=['Wall of Force|PHB'];cases.append(bad)
        bad=choices(10);bad['growth'][9]['add']=['wall of force|XPHB'];cases.append(bad)
        bad=choices(10);bad['growth'][0]['add'][1]='healing word|XPHB';cases.append(bad)
        bad=choices(10);bad['growth'].pop(4);cases.append(bad)
        bad=choices(10);bad['growth'][9]['replace'][0]['add']='Eldritch Blast|XPHB';cases.append(bad)
        bad=choices(10);bad['growth'][9]['event']='long-rest';cases.append(bad)
        bad=choices(10);bad['prepared'][-1]='Misty Step';cases.append(bad)
        for i,data in enumerate(cases):
            with self.subTest(i=i),self.assertRaises(ValueError):self.branch(**data)

    def test_all_levels_and_fixed_level20_source_are_separate(self):
        packet=inputs.produce('Bard',20);source=source_access.build('Bard',20)
        parent=party_edition.join('Bard:20:0:0:0:0',packet,source)
        branch=select_base(packet,0,0);result=branch(**choices(20));child=result['sourcePacket'];a=result['access']
        for row,count in zip(child['journal'],PREPARED,strict=True):self.assertEqual(len(row['after']),count)
        for level in [12,14,16]:
            self.assertEqual(child['journal'][level-1]['newAllowance'],0)
            bad=choices(20);bad['growth'][level-1]['add']=['Jump|XPHB']
            with self.assertRaisesRegex(ValueError,'exactly 0'):branch(**bad)
        self.assertEqual(len(a['learnedSlots']),22)
        self.assertEqual({g['resource'] for g in child['independentFixed']},{'Power Word Heal','Power Word Kill'})
        self.assertEqual(set(a['planner']['alwaysPrepared']),{'Power Word Heal','Power Word Kill'})
        self.assertTrue(all(g['payment']=='unbound' for g in child['independentFixed']))
        self.assertFalse(set(a['learnedSlots'])&{'Power Word Heal','Power Word Kill'})
        self.assertEqual(set(parent['profile']['known'])-set(parent['access']['learnedSlots']),
                         set(child['profile']['known'])-set(a['learnedSlots']))
        # A separately paid historical ordinary selection is retained even
        # when the level20 fixed feature later grants the same spell.
        overlap=choices(20);overlap['growth'][16]['add']=['Power Word Heal|XPHB']
        overlap['prepared'].remove('Foresight');overlap['prepared'].append('Power Word Heal')
        r=branch(**overlap);self.assertEqual(len(r['access']['learnedSlots']),22)
        self.assertIn('Power Word Heal',r['access']['learnedSlots'])
        self.assertEqual(r['access']['occupancy']['confirmedVacancies'],0)

    def test_authentication_and_output_detachment(self):
        changed=deepcopy(self.packet);changed['profiles'][self.family]['alternatives'][0]['stat'][5]+=1
        with self.assertRaisesRegex(ValueError,'complete source input'):select_base(changed,self.family,0)
        changed=deepcopy(self.packet);changed['world']['spells']['Bless']['time']['number']+=1
        with self.assertRaisesRegex(ValueError,'complete source input'):select_base(changed,self.family,0)
        r=self.branch(**choices(10));digest=r['sourcePacketSha256'];r['sourcePacket']['profile']['stat'].clear();r['access']['featureEvidence'].clear()
        self.assertEqual(self.branch(**choices(10))['sourcePacketSha256'],digest)
        self.assertEqual(source_access.stamp(self.packet),self.parent['inputSha256'])
        for level in [0,21,True]:
            bad=deepcopy(self.packet);bad['level']=level
            with self.assertRaisesRegex(ValueError,'1..20'):select_base(bad,self.family,0)
        with self.assertRaisesRegex(ValueError,'indices'):select_base(self.packet,True,0)
        with self.assertRaisesRegex(ValueError,'BASE Bard'):select_base(inputs.produce('Wizard',9),0,0)


if __name__=='__main__':unittest.main()
