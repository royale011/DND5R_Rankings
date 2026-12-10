"""Independent v1 counterexamples and their bounded source-driven v2 fixes."""
from copy import deepcopy
import unittest
from strength.adventure.wizard_selection.validate import Selection, Invalid, Gap
from strength.adventure.wizard_selection.examples import PROFILES, u
from test_wizard_selection import RULES, POLICY, prefix, prepare5, rest_event, text, copy_event

class SelectionV2Boundaries(unittest.TestCase):
    def test_unbound_subclass_is_not_reported_as_rules_illegality(self):
        for subclass in ('Conjurer', 'Bladesinger', 'Unknown School'):
            with self.assertRaisesRegex(Gap, 'subclass source is not bound'):
                Selection(RULES, policy=POLICY, subclass=subclass, savant_level3='initial-two')

    def test_missing_actor_identity_cannot_receive_an_unaddressed_message(self):
        for actor in (None, '', ' ', 0, [], {}):
            with self.assertRaisesRegex(Invalid, 'actor identity'):
                Selection(RULES, policy=POLICY, subclass='Diviner', savant_level3='initial-two', actor=actor)
        valid=Selection(RULES, policy=POLICY, subclass='Diviner', savant_level3='initial-two')
        valid.observe({'id':'no-recipient','at':0,'kind':'reported-claim',
                       'source_ref':'fixture:no-recipient','tags':['secret-route']})
        self.assertEqual(valid.policy_view()['information'], [])

    def unchanged(self, s, exc, action):
        before=s.snapshot()
        with self.assertRaises(exc):action()
        self.assertEqual(s.snapshot(),before)

    def test_passive_report_during_a_qualified_long_rest_is_not_an_interruption(self):
        s=prefix(5);prepare5(s);start=s.state['now'];old=list(s.state['prepared'])
        s.observe({'id':'light-conversation','at':start+3600,'recipient':'wizard','kind':'reported-claim',
                   'source_ref':'qualified:brief-conversation-within-two-light-hours','tags':['route']})
        s.rest({'id':'lr-with-report','kind':'long-rest','start':start,'at':start+28800,
                'rest_method':'ordinary-physical','qualified_rest_ref':'asserted:6h-sleep-2h-light-including-report',
                'book_access_ref':'asserted:readable-own-book','ordinary':old})
        self.assertEqual(s.state['prepared'],old)
        self.assertEqual(s.state['occupied'],[{'kind':'long-rest','start':start,'end':start+28800,'event_id':'lr-with-report'}])

    def test_passively_heard_message_does_not_erase_dedicated_copying_time(self):
        s=prefix(5);text(s,'Alarm');start=s.state['now']
        s.observe({'id':'heard-only','at':start+3600,'recipient':'wizard','kind':'reported-claim',
                   'source_ref':'asserted:passive-message-no-actor-work','tags':['route']})
        s.copy({'id':'copy-with-message','start':start,'at':start+7200,'text_id':'text','spell':u('Alarm'),
                'gp':50,'arcana_total':11,'completion_ref':'asserted:two-complete-hours'})
        self.assertIn(u('Alarm'),s.state['book']);self.assertFalse(s.state['texts']['text']['active'])
        self.assertEqual(s.state['money_gp'],250)

    def test_two_copy_intervals_may_not_overlap_even_with_later_completion_records(self):
        s=prefix(5);text(s,'Alarm',name='one');text(s,'Identify',name='two');start=s.state['now']
        s.copy(copy_event(s,'Alarm',name='one',total=11))
        self.unchanged(s,Invalid,lambda:s.copy({'id':'overlap','start':start+3600,'at':start+10800,
            'text_id':'two','spell':u('Identify'),'gp':50,'arcana_total':11,'completion_ref':'asserted:second-copy'}))
        s.copy(copy_event(s,'Identify',name='two',total=11))
        self.assertEqual(len(s.state['occupied']),2);self.assertEqual(s.state['money_gp'],200)

    def test_rest_and_copy_compatibility_is_unbound_in_both_reporting_orders(self):
        for first in ['copy','rest']:
            s=prefix(5);prepare5(s);text(s,'Alarm');start=s.state['now'];old=list(s.state['prepared'])
            if first=='copy':
                s.copy(copy_event(s,'Alarm',total=11))
                self.unchanged(s,Gap,lambda:s.rest({'id':'overlap-rest','kind':'long-rest','start':start,
                    'at':start+28800,'rest_method':'ordinary-physical','qualified_rest_ref':'asserted:rest',
                    'book_access_ref':'asserted:book','ordinary':old}))
            else:
                s.rest(rest_event(s,'first-rest','long-rest',ordinary=old))
                self.unchanged(s,Gap,lambda:s.copy({'id':'overlap-copy','start':start+25200,'at':start+32400,
                    'text_id':'text','spell':u('Alarm'),'gp':50,'arcana_total':11,'completion_ref':'asserted:copy'}))

    def test_text_obtained_midway_cannot_be_backdated_to_the_start_of_copying(self):
        s=prefix(5);start=s.state['now']
        s.observe({'id':'rumor','at':start+3600,'recipient':'wizard','kind':'reported-claim',
                   'source_ref':'asserted:rumor-only','tags':['possible-scroll']})
        text(s,'Alarm')
        self.unchanged(s,Invalid,lambda:s.copy({'id':'backdate-source','start':start,'at':start+7200,
            'text_id':'text','spell':u('Alarm'),'gp':50,'arcana_total':11,'completion_ref':'claimed:copy'}))

    def test_later_level_cannot_supply_the_missing_rank_at_copy_start(self):
        s=prefix(4);text(s,'Counterspell');start=s.state['now']
        s.level({'id':'gain5-during-interval','at':start+3600,'wizard_level':5,
                 'ordinary':[u('Hypnotic Pattern'),u("Leomund's Tiny Hut")],'savant':[u('Clairvoyance')]})
        self.unchanged(s,Invalid,lambda:s.copy({'id':'backdate-rank','start':start,'at':start+21600,
            'text_id':'text','spell':u('Counterspell'),'gp':150,'arcana_total':13,'completion_ref':'claimed:copy'}))
        s.copy(copy_event(s))
        self.assertIn(u('Counterspell'),s.state['book'])

    def test_information_does_not_consume_interval_budget_or_change_query_state(self):
        s=prefix(4);before=s.snapshot();s.policy_view();s.recommend(5,[u('Alarm'),u('Identify')])
        self.assertEqual(s.snapshot(),before);self.assertEqual(s.state['occupied'],[])

    def test_special_single_scroll_with_multiple_spells_is_an_unbound_source(self):
        s=prefix(5)
        self.unchanged(s,Gap,lambda:s.acquire_text({'id':'special','at':s.state['now'],'text_id':'one-physical-scroll',
            'kind':'scroll','source_ref':'module:printed-multi-spell-scroll','accessible_ref':'asserted:received-source',
            'available_at':s.state['now'],'spells':[u('Alarm'),u('Identify')]}))
        self.assertEqual(s.state['texts'],{})

    def policy(self, route, day, **extra):
        record={'route':route,'accessible_on':day,'access_ref':'asserted:actual-early-title-access'}
        if route=='gencon-physical':record['acquisition_ref']='asserted:actual-Gen-Con-copy-obtained'
        else:record.update(digital_preorder_ref='asserted:digital-PHB-preorder',subscription_ref='asserted:matching-active-tier')
        record.update(extra)
        return {**POLICY,'sample_date':day,'early_access':{'XPHB':record}}

    def initialize(self, policy, selected_on=None, selected_at=None):
        s=Selection(RULES,policy=policy,subclass='Diviner',savant_level3='initial-two')
        e={'id':'level1','at':0,'wizard_level':1,'ordinary':[u(x) for x in PROFILES['control_for_martials']['levels'][0]]}
        if selected_on:e['selected_on']=selected_on
        if selected_at:e['selected_at']=selected_at
        s.level(e)
        return s

    def test_known_Master_Hero_and_GenCon_access_do_not_wait_for_general_release(self):
        for route,day in [('ddb-master','2024-09-03'),('ddb-hero','2024-09-10'),('gencon-physical','2024-08-02')]:
            s=self.initialize(self.policy(route,day))
            self.assertEqual(len(s.state['ordinary_paid']),6)
            self.assertEqual(s.state['history'][0]['book_access']['basis'],'declared-known-early-access')
            self.assertFalse(s.state['history'][0]['book_access']['live_entitlement_verified'])

    def test_unknown_early_permission_and_subscription_or_ticket_alone_remain_Gap(self):
        with self.assertRaises(Gap):self.initialize({**POLICY,'sample_date':'2024-09-03'})
        for route,day,missing in [('ddb-master','2024-09-03','digital_preorder_ref'),
                                  ('ddb-master','2024-09-03','subscription_ref'),
                                  ('gencon-physical','2024-08-02','acquisition_ref')]:
            p=self.policy(route,day);del p['early_access']['XPHB'][missing]
            with self.assertRaises(Gap):self.initialize(p)
        p=self.policy('reviewer-preview','2024-07-01')
        with self.assertRaises(Gap):self.initialize(p)

    def test_known_route_cannot_start_before_its_window_or_actual_access(self):
        with self.assertRaises(Invalid):self.initialize(self.policy('ddb-hero','2024-09-03'))
        with self.assertRaises(Invalid):self.initialize(self.policy('gencon-physical','2024-07-31'))
        p=self.policy('ddb-master','2024-09-03',accessible_on='2024-09-04')
        with self.assertRaises(Invalid):self.initialize(p)

    def test_GenCon_first_day_respects_15_EDT_and_missing_precision_is_unknown(self):
        with self.assertRaises(Gap):self.initialize(self.policy('gencon-physical','2024-08-01'))
        p=self.policy('gencon-physical','2024-08-01',accessible_at='2024-08-01T15:05:00-04:00')
        p['sample_at']='2024-08-01T15:30:00-04:00';self.initialize(p)
        with self.assertRaises(Invalid):self.initialize(p,selected_at='2024-08-01T16:00:00-04:00')
        historical={**p,'history_mode':'asserted-campaign-history'}
        with self.assertRaises(Gap):self.initialize(historical,selected_on='2024-08-01')
        self.initialize(historical,selected_on='2024-08-01',selected_at='2024-08-01T15:20:00-04:00')
        p['sample_at']='2024-08-01T14:59:00-04:00'
        with self.assertRaises(Invalid):self.initialize(p)
        p['sample_at']='2024-08-01T15:01:00-04:00'
        with self.assertRaises(Invalid):self.initialize(p)
        p['sample_at']='2024-08-01T15:30:00'
        with self.assertRaises(Gap):self.initialize(p)

    def test_first_day_timezone_does_not_become_a_free_next_calendar_day(self):
        p=self.policy('gencon-physical','2024-08-02')
        p['sample_at']='2024-08-02T02:00:00+08:00'
        with self.assertRaises(Invalid):self.initialize(p)

    def test_early_access_does_not_override_table_shelf_and_history_dates(self):
        p=self.policy('ddb-master','2024-09-03');p['allowed_books']=[]
        with self.assertRaises(Invalid):self.initialize(p)
        p={**POLICY,'history_mode':'asserted-campaign-history'}
        with self.assertRaises(Gap):self.initialize(p,selected_on='2024-09-03')
        p['early_access']=self.policy('ddb-master','2024-09-03')['early_access']
        self.initialize(p,selected_on='2024-09-03')
        p={**POLICY,'sample_date':'2024-09-17'};self.initialize(p)

    def test_invalid_early_access_record_does_not_consume_the_level_event(self):
        for value,error in [(None,Gap),(False,Invalid)]:
            p={**POLICY,'sample_date':'2024-09-03','early_access':value}
            s=Selection(RULES,policy=p,subclass='Diviner',savant_level3='initial-two')
            e={'id':'level1','at':0,'wizard_level':1,'ordinary':[u(x) for x in PROFILES['control_for_martials']['levels'][0]]}
            self.unchanged(s,error,lambda:s.level(e))

if __name__=='__main__':unittest.main()
