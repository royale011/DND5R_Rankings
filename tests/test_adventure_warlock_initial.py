import json,unittest,subprocess,tempfile
from strength.adventure import party_battle_edition
from strength.adventure.live_pilot import ROOT
from copy import deepcopy
from strength.adventure import inputs,source_access,party_edition,cantrip_choices,pact_tome,warlock_invocation_choices as choices,steading_choices

class InitialInvocations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pick=steading_choices.PICKS[2];inp=inputs.produce('Warlock',11);access=source_access.build('Warlock',11)
        cls.parent=party_edition.join(cls.pick,inp,access)
        cls.sel,_=cantrip_choices._derive(cls.pick,cls.parent,inp,access,steading_choices.CANTRIPS[cls.pick])
        base=party_edition.read_ref(cls.sel['access']['classRef']);cls.table=base['classTableGroups'][0];cls.rule=pact_tome.rules()['invocations']
    def q(self,x):return choices.qualify(x,self.sel,self.table,self.rule)
    def test_exact_current_choices_keep_paid_parent_and_fill_each_real_level(self):
        before=deepcopy(self.sel);r=self.q(steading_choices.invocation_journal())
        self.assertEqual(self.sel,before);self.assertEqual(len(r['known']),7)
        self.assertEqual([x['acquiredAt'] for x in r['known']],[1,2,2,5,5,7,9])
        self.assertEqual(r['known'][1]['prerequisiteEvidence']['knownSince'],1)
        self.assertEqual(self.sel['profile']['arcanum'],['True Seeing'])
        self.assertEqual(self.sel['access']['selectedBuild']['selected'],self.parent['access']['selectedBuild']['selected'])
        self.assertEqual(r['phase'],'new-initial-build-before-briefing')
    def test_late_cantrip_cannot_pay_an_earlier_prerequisite(self):
        x=steading_choices.invocation_journal();x['cantripHistory'][0]['gained'][0]='Prestidigitation|XPHB';x['cantripHistory'][9]['gained'][0]='Eldritch Blast|XPHB'
        with self.assertRaisesRegex(ValueError,'not actually known'):self.q(x)
    def test_table_level_and_tome_prerequisites_are_real(self):
        for change in ['early','missing-tome','duplicate','missing-position']:
            x=steading_choices.invocation_journal()
            if change=='early':x['levels'][4]['gained'][0]={'invocation':'Gift of the Protectors|XPHB'}
            if change=='missing-tome':x['levels'][0]['gained'][0]={'invocation':'Armor of Shadows|XPHB'}
            if change=='duplicate':x['levels'][4]['gained'][0]={'invocation':'Eldritch Mind|XPHB'}
            if change=='missing-position':x['levels'][4]['gained'].pop()
            with self.subTest(change=change),self.assertRaises(ValueError):self.q(x)
    def test_unbound_origin_feat_or_replacement_is_not_silently_accepted(self):
        x=steading_choices.invocation_journal();x['levels'][6]['gained'][0]={'invocation':'Lessons of the First Ones|XPHB'}
        with self.assertRaisesRegex(ValueError,'own source binding'):self.q(x)
        x=steading_choices.invocation_journal();x['levels'][6]['replaced']=[['Pact of the Tome|XPHB','Pact of the Blade|XPHB']]
        with self.assertRaisesRegex(ValueError,'unreplaced'):self.q(x)
    def test_true_strike_repelling_uses_printed_weapon_attack_but_not_spear_range(self):
        inp=inputs.produce('Warlock',11);access=source_access.build('Warlock',11)
        parent=party_edition.join(self.pick,inp,access)
        selected=['Eldritch Blast|XPHB','True Strike|XPHB','Mage Hand|XPHB','Prestidigitation|XPHB']
        sel,_=cantrip_choices._derive(self.pick,parent,inp,access,selected)
        x=steading_choices.invocation_journal();x['cantripHistory'][0]['gained']=selected[:2];x['cantripHistory'][3]['gained']=[selected[2]]
        x['levels'][1]['gained'][1]['cantrip']='True Strike|XPHB'
        r=choices.qualify(x,sel,self.table,self.rule)
        self.assertEqual(r['known'][2]['cantrip'],'True Strike|XPHB')
        x['levels'][6]['gained']=[{'invocation':'Eldritch Spear|XPHB','cantrip':'True Strike|XPHB'}]
        with self.assertRaisesRegex(ValueError,'range'):choices.qualify(x,sel,self.table,self.rule)

    def test_actual_cold_shared_party_initial_journal_and_book_lifetime(self):
        with tempfile.TemporaryDirectory() as work:
            out=party_battle_edition.build(work,steading_choices.PICKS,cantrip_choices=steading_choices.CANTRIPS,
                invocation_choices={self.pick:steading_choices.invocation_journal()})
            subprocess.run(['node','tests/adventure_warlock_initial.mjs',str(out)],cwd=ROOT,check=True,timeout=90)

    def test_unbound_independent_preparation_overlap_does_not_spend_rest_or_block_other_tome_choices(self):
        history=steading_choices.invocation_journal()
        history['levels'][6]['gained']=[{'invocation':'Pact of the Chain|XPHB'}]
        with tempfile.TemporaryDirectory() as work:
            out=party_battle_edition.build(work,steading_choices.PICKS,cantrip_choices=steading_choices.CANTRIPS,
                invocation_choices={self.pick:history})
            subprocess.run(['node','tests/adventure_warlock_initial.mjs',str(out),'chain'],cwd=ROOT,check=True,timeout=90)

    def test_catalogue_does_not_claim_effects_or_other_printings_absent(self):
        r=choices.catalogue();self.assertGreater(len(r),20);self.assertTrue(all(not x['executionBound'] for x in r))
        self.assertIn('Otherworldly Leap|XPHB',{x['uid'] for x in r});self.assertIn('Visions of Distant Realms|XPHB',{x['uid'] for x in r})

if __name__=='__main__':unittest.main()
