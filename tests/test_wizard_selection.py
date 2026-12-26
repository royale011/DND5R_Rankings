"""Source-backed declarative boundaries; deliberately no Actor/IO assertions."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from strength.adventure.wizard_selection.validate import Rules, Selection, Invalid, Gap, HERE
from strength.adventure.wizard_selection.examples import PROFILES, build_profile, build_prefix, u

ROOT=Path(__file__).resolve().parents[1]
RULES=Rules(ROOT)
POLICY={'allowed_books':['XPHB'],'sample_date':'2026-12-10','history_mode':'initial-reconstruction'}

def prefix(level=4, name='control_for_martials', interpretation='initial-two', money=300):
    p=PROFILES[name]
    s=Selection(RULES,policy=POLICY,subclass=p['subclass'],savant_level3=interpretation,money_gp=money)
    for lv,names in enumerate(p['levels'][:level],1):
        savant=[u(x) for x in p['savant'].get(lv,[])]
        if lv==3 and interpretation.endswith('new-slot'):
            savant.append(u(p['savant_extra3']))
        s.level({'id':'level'+str(lv),'at':(lv-1)*86400,'wizard_level':lv,
                 'ordinary':[u(x) for x in names],'savant':savant})
    return s

def prepare5(s):
    s.prepare_initial({'id':'initial-prep','at':s.state['now'],'ordinary':[u(x) for x in
        ['Shield','Mage Armor','Sleep','Feather Fall','Web','Misty Step','Invisibility','Hypnotic Pattern','See Invisibility']]})

def rest_event(s, name, kind='short-rest', **fields):
    duration=3600 if kind=='short-rest' else 28800
    return dict(id=name,kind=kind,start=s.state['now'],at=s.state['now']+duration,
                qualified_rest_ref='asserted:qualified-rest',book_access_ref='asserted:readable-own-book',
                rest_method='ordinary-physical',**fields)

def text(s, spell='Counterspell', kind='scroll', name='text'):
    s.acquire_text({'id':'acquire-'+name,'at':s.state['now'],'text_id':name,'kind':kind,
                    'source_ref':'scenario:actually-obtained-text','accessible_ref':'declared:current-readable-access',
                    'available_at':s.state['now'],'spells':[u(spell)]})

def copy_event(s, spell='Counterspell', name='text', total=13):
    rank=RULES.spell(u(spell),POLICY)['level']
    return {'id':'copy-'+name,'text_id':name,'start':s.state['now'],'at':s.state['now']+7200*rank,
            'spell':u(spell),'gp':50*rank,'arcana_total':total,'completion_ref':'asserted:copy-completed'}

class WizardSelectionTests(unittest.TestCase):
    def rejects_unchanged(self, s, exc, fn):
        old=s.snapshot()
        with self.assertRaises(exc):fn()
        self.assertEqual(s.snapshot(),old)

    def test_six_joint_examples_are_conditional_not_population_marginals(self):
        community={x['id'] for x in json.loads((HERE/'community-evidence.json').read_text())['records']}
        for name in PROFILES:
            for ref in PROFILES[name]['support']:
                self.assertTrue(ref in community or ref.startswith('rule:') and ref[5:] in RULES.pins['objects'])
            for interpretation in ['initial-two','initial-two-plus-new-slot']:
                q=build_profile(RULES,name,interpretation)
                self.assertEqual((len(q['ordinary_paid']),len(q['prepared'])),(24,15))
                self.assertIsNone(q['weight']);self.assertIsNone(q['population_probability'])
                self.assertFalse(q['execution_bound']);self.assertIsNone(q['formal_score'])
        a=build_profile(RULES,'control_for_martials');b=build_profile(RULES,'damage_with_other_control')
        self.assertIn(u('Shield'),a['history'][0]['ordinary'])
        self.assertNotIn(u('Shield'),b['history'][0]['ordinary'])
        self.assertNotIn(u('Fireball'),a['book']);self.assertIn(u('Fireball'),b['book'])

    def test_source_drift_is_refused_without_editing_source_files(self):
        with tempfile.TemporaryDirectory() as d:
            pins=json.loads((HERE/'source-pins.json').read_text());pins['objects']['spellcasting']['sha256']='0'*64
            Path(d,'source-pins.json').write_text(json.dumps(pins))
            with self.assertRaises(Invalid):Rules(ROOT,d)

    def test_duplicate_aliases_skip_and_replay_cannot_create_positions(self):
        s=prefix(1);self.rejects_unchanged(s,Invalid,lambda:s.level({'id':'level1','at':1,'wizard_level':2,'ordinary':[u('Alarm'),u('Identify')]}))
        self.rejects_unchanged(s,Invalid,lambda:s.level({'id':'skip','at':1,'wizard_level':3,'ordinary':[u('Web'),u('Misty Step')],'savant':[u('Augury'),u('See Invisibility')]}))
        self.rejects_unchanged(s,Invalid,lambda:s.level({'id':'dup','at':1,'wizard_level':2,'ordinary':['Alarm|XPHB','alarm|xphb']}))

    def test_rank_ceiling_and_new_positions_are_not_current_prepared_capacity(self):
        s=prefix(4)
        self.rejects_unchanged(s,Invalid,lambda:s.level({'id':'extra','at':s.state['now'],'wizard_level':5,
            'ordinary':[u('Fireball'),u('Fly'),u('Counterspell')],'savant':[u('Clairvoyance')]}))
        a=prefix(3)
        self.rejects_unchanged(a,Invalid,lambda:a.level({'id':'early','at':a.state['now'],'wizard_level':4,
            'ordinary':[u('Fireball'),u('Fly')]}))

    def test_savant_interpretations_are_both_explicit_and_separate(self):
        with self.assertRaises(Gap):Selection(RULES,policy=POLICY,subclass='Diviner',savant_level3=None)
        a=prefix(7);b=prefix(7,interpretation='initial-two-plus-new-slot')
        self.assertEqual(len(a.state['ordinary_paid']),18);self.assertEqual(len(b.state['ordinary_paid']),18)
        self.assertEqual(len(a.state['savant_paid']),4);self.assertEqual(len(b.state['savant_paid']),5)
        self.assertEqual([(r['ordinary'],r['savant']) for r in a.state['history'][:2]],
                         [(r['ordinary'],r['savant']) for r in b.state['history'][:2]])
        self.assertIn(u('Divination'),a.state['book'])

    def test_savant_school_and_cantrip_dont_create_generic_free_slots(self):
        s=prefix(2,name='damage_with_other_control')
        event={'id':'school','at':s.state['now'],'wizard_level':3,'ordinary':[u('Web'),u('Misty Step')],
               'savant':[u('Augury'),u('See Invisibility')]}
        self.rejects_unchanged(s,Invalid,lambda:s.level(event))
        event['savant']=[u('Ray of Frost'),u('Shatter')]
        self.rejects_unchanged(s,Gap,lambda:s.level(event))

    def test_optional_same_level_savant_opportunity_can_explicitly_be_declined(self):
        s=prefix(2,interpretation='initial-two-plus-new-slot')
        s.level({'id':'lv3','at':s.state['now'],'wizard_level':3,
                 'ordinary':[u('Web'),u('Misty Step')],'savant':[u('Augury'),u('See Invisibility')],
                 'decline_optional_savant':True})
        self.assertEqual(len(s.state['ordinary_paid']),10)
        self.assertEqual(len(s.state['savant_paid']),2)
        self.assertTrue(s.state['history'][-1]['decline_optional_savant'])

    def test_later_always_prepared_does_not_refund_paid_book_history(self):
        q=build_profile(RULES,'defence_and_utility')
        self.assertIn(u('Dispel Magic'),q['ordinary_paid'])
        self.assertIn(u('Dispel Magic'),q['book'])
        self.assertNotIn(u('Dispel Magic'),q['prepared'])
        self.assertEqual(set(q['always']),{u('Dispel Magic'),u('Counterspell')})
        self.assertEqual(len(q['ordinary_paid']),24);self.assertEqual(len(q['prepared']),15)

    def test_existing_independent_grant_changes_only_an_explicit_priority_preference(self):
        overrides=dict(PROFILES['defence_and_utility']['savant']);overrides[5]=['Magic Circle']
        s=build_prefix(RULES,'defence_and_utility',savant_overrides=overrides)
        picks=[u('Counterspell'),u('Globe of Invulnerability'),u('Mass Suggestion')]
        before=s.snapshot()
        self.assertEqual(s.recommend(11,picks),picks[:2])
        self.assertEqual(s.recommend(11,picks,defer_always_prepared=True),picks[1:])
        self.assertEqual(s.snapshot(),before)
        self.assertIn(u('Dispel Magic'),s.state['ordinary_paid'])

    def test_shelf_date_and_unknown_printing_do_not_expand_permissions(self):
        s=prefix(1)
        self.rejects_unchanged(s,Invalid,lambda:s.level({'id':'badbook','at':1,'wizard_level':2,
            'ordinary':['Silvery Barbs|SCC',u('Alarm')]}))
        p={**POLICY,'allowed_books':['XPHB','SCC']}
        with self.assertRaises(Gap):RULES.spell('Silvery Barbs|SCC',p)
        with self.assertRaises(Gap):RULES.spell(u('Shield'),{**POLICY,'sample_date':'2024-08-01'})
        self.rejects_unchanged(s,Invalid,lambda:s.level({'id':'future','at':1,'wizard_level':2,
            'selected_on':'2027-01-01','ordinary':[u('Alarm'),u('Identify')]}))

    def test_legal_source_tables_extend_to17_not_only_example_level10(self):
        s=prefix(10)
        all_spells=sorted(sp['name']+'|XPHB' for sp in RULES.spells.values()
                          if sp['source']=='XPHB' and sp['level']>0)
        for lv in range(11,18):
            eligible=[];divination=[]
            for uid in all_spells:
                try:sp=RULES.wizard(uid,POLICY,lv)
                except Invalid:continue
                if uid not in s.state['book']:eligible.append(uid)
                if sp['school']=='D':divination.append(uid)
            ordinary=[u('Wish'),u('True Polymorph')] if lv==17 else eligible[:2]
            savant=[next(x for x in divination if x not in ordinary)] if lv%2 else []
            s.level({'id':'extended'+str(lv),'at':lv*86400,'wizard_level':lv,'ordinary':ordinary,'savant':savant})
        self.assertEqual((s.state['level'],len(s.state['ordinary_paid'])),(17,38))
        self.assertIn(u('Wish'),s.state['book'])
        self.rejects_unchanged(s,Gap,lambda:s.level({'id':'e18','at':18*86400,'wizard_level':18,'ordinary':[]}))

    def test_known_low_level_supply_changes_priority_only_when_received(self):
        a=prefix(4);b=prefix(4);c=prefix(4)
        candidates=[u(x) for x in ['Alarm','Identify','Fly','Hypnotic Pattern']]
        preference={'reliable-low-level-text':[u('Fly'),u('Hypnotic Pattern')]}
        for state,recipient in [(b,'other-party-member'),(c,'wizard')]:
            state.observe({'id':'catalog-observed','at':state.state['now']+1,'kind':'observed',
                           'recipient':recipient,'source_ref':'condition:visible-library-catalog-and-access-terms',
                           'tags':['reliable-low-level-text']})
        before=c.snapshot()
        self.assertEqual(a.recommend(5,candidates,information_preferences=preference),[u('Alarm'),u('Identify')])
        self.assertEqual(b.recommend(5,candidates,information_preferences=preference),[u('Alarm'),u('Identify')])
        self.assertEqual(b.policy_view()['information'],[])
        self.assertNotIn('events',b.policy_view())
        self.assertEqual(c.recommend(5,candidates,information_preferences=preference),[u('Fly'),u('Hypnotic Pattern')])
        self.assertEqual(c.snapshot(),before)
        self.assertNotIn(u('Alarm'),c.state['book'])

    def test_unknown_future_loot_does_not_become_current_book_or_selection(self):
        s=prefix(4);before=s.recommend(5,[u('Alarm'),u('Identify'),u('Fly')])
        self.rejects_unchanged(s,Invalid,lambda:s.acquire_text({'id':'future','at':s.state['now'],'text_id':'future',
          'kind':'foreign-book','source_ref':'module:unseen-future-room','accessible_ref':'not-yet',
          'available_at':s.state['now']+86400,'spells':[u('Alarm')]}))
        self.assertEqual(s.recommend(5,[u('Alarm'),u('Identify'),u('Fly')]),before)

    def test_new_book_entry_can_affect_future_free_choice_without_refund(self):
        s=prefix(4);paid=list(s.state['ordinary_paid'])
        text(s,'Alarm');s.copy(copy_event(s,'Alarm',total=11))
        self.assertEqual(s.recommend(5,[u('Alarm'),u('Identify'),u('Fly')]),[u('Identify'),u('Fly')])
        self.assertEqual(s.state['ordinary_paid'],paid);self.assertEqual(s.state['money_gp'],250)

    def test_scroll_copy_failure_is_not_a_book_grant_and_consumes_same_budget(self):
        s=prefix(5);prepare5(s);text(s)
        e=copy_event(s,total=12);before_book=deepcopy(s.state['book']);before_prepared=list(s.state['prepared'])
        result=s.copy(e)
        self.assertFalse(result['success']);self.assertFalse(result['execution_bound'])
        self.assertEqual(s.state['book'],before_book);self.assertEqual(s.state['prepared'],before_prepared)
        self.assertEqual(s.state['money_gp'],150);self.assertFalse(s.state['texts']['text']['active'])
        self.rejects_unchanged(s,Invalid,lambda:s.copy(e))

    def test_successful_asserted_copy_still_needs_a_preparation_window(self):
        s=prefix(5);prepare5(s);old=list(s.state['prepared'])
        s.observe({'id':'scroll-rumor','at':s.state['now'],'kind':'reported-claim','recipient':'wizard',
                   'source_ref':'asserted:NPC-reports-a-counterspell-scroll','tags':['possible-scroll-source']})
        self.assertEqual(s.state['texts'],{});self.assertNotIn(u('Counterspell'),s.state['book'])
        text(s)
        self.assertIn('text',s.state['texts']);self.assertNotIn(u('Counterspell'),s.state['book'])
        s.copy(copy_event(s));self.assertEqual(s.state['prepared'],old)
        self.assertIn(u('Counterspell'),s.state['book'])
        e=rest_event(s,'memorize',changes=[{'old':u('Sleep'),'new':u('Counterspell')}])
        s.rest(e);self.assertIn(u('Counterspell'),s.state['prepared'])
        self.assertEqual(s.state['now'],e['at']);self.assertFalse(s.execution_bound)
        self.rejects_unchanged(s,Invalid,lambda:s.rest(e))

    def test_foreign_book_readability_and_scroll_copy_are_different(self):
        s=prefix(5);text(s,'Counterspell',kind='foreign-book')
        e=copy_event(s);del e['arcana_total']
        self.rejects_unchanged(s,Gap,lambda:s.copy(e))
        e['readability_ref']='explicit-interpretation:Identify-covers-this-copy-period'
        self.assertTrue(s.copy(e)['success']);self.assertTrue(s.state['texts']['text']['active'])

    def test_copy_above_wizard_rank_or_without_budget_is_not_authorized(self):
        s=prefix(4);text(s)
        self.rejects_unchanged(s,Invalid,lambda:s.copy(copy_event(s)))
        s=prefix(5,money=149);text(s)
        self.rejects_unchanged(s,Invalid,lambda:s.copy(copy_event(s)))
        s=prefix(5,money=None);text(s)
        self.rejects_unchanged(s,Gap,lambda:s.copy(copy_event(s)))

    def test_level12_book_growth_is_not_an_extra_preparation_window(self):
        s=prefix(10)
        s.prepare_initial({'id':'prep10','at':s.state['now'],
                           'ordinary':[u(x) for x in PROFILES['control_for_martials']['prepared']]})
        s.level({'id':'lv11','at':11*86400,'wizard_level':11,
                 'ordinary':[u('Mass Suggestion'),u('Globe of Invulnerability')],
                 'savant':[u('True Seeing')],'prepare_add':[u('Mass Suggestion')]})
        old=list(s.state['prepared'])
        e={'id':'lv12','at':12*86400,'wizard_level':12,
           'ordinary':[u('Chain Lightning'),u('Disintegrate')],
           'prepare_add':[u('Globe of Invulnerability')]}
        self.rejects_unchanged(s,Invalid,lambda:s.level(e))
        e['prepare_add']=[];s.level(e)
        self.assertEqual(s.state['prepared'],old);self.assertEqual(len(s.state['ordinary_paid']),28)

    def test_information_and_next_day_rest_do_not_replace_book_history(self):
        s=prefix(5);prepare5(s);before_book=deepcopy(s.state['book'])
        s.observe({'id':'water-info','at':s.state['now'],'kind':'reported-claim','recipient':'wizard',
                   'source_ref':'asserted:scout-report','tags':['underwater-route']})
        planned=[u('Water Breathing') if x==u('Sleep') else x for x in s.state['prepared']]
        self.rejects_unchanged(s,Invalid,lambda:s.rest(rest_event(s,'want-unowned','long-rest',ordinary=planned)))
        s.rest(rest_event(s,'real-list','long-rest',ordinary=list(reversed(s.state['prepared']))))
        self.assertEqual(s.state['book'],before_book)
        self.rejects_unchanged(s,Invalid,lambda:s.prepare_initial({'id':'free-reset','at':s.state['now'],'ordinary':planned}))

    def test_memorize_one_only_and_nonordinary_rest_benefits_remain_gap(self):
        s=prefix(5);prepare5(s)
        changes=[{'old':u('Sleep'),'new':u('Rope Trick')},{'old':u('Feather Fall'),'new':u('Clairvoyance')}]
        self.rejects_unchanged(s,Invalid,lambda:s.rest(rest_event(s,'two',changes=changes)))
        e=rest_event(s,'magic-rest',changes=changes[:1]);e['rest_method']='unbound-magical-rest-benefit'
        self.rejects_unchanged(s,Gap,lambda:s.rest(e))

if __name__=='__main__':unittest.main()
