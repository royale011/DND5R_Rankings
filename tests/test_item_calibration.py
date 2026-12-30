"""Synthetic source/budget/protocol audits, explicitly not native battle tests."""
import copy
import json
from pathlib import Path
import unittest
import os
from strength.adventure.item_rules import (build_catalog,read_sources,party_guidance,starting_guidance,craft_quote,
    eligible_plan,audit_plan_growth,attunement_limit,require_book_access,market_reference,wizard_copy_quote,
    scroll_disposition,audit_configuration,AwardTracker,Invalid,Gap)
from strength.adventure.item_inventory import InventoryAudit,CraftAudit
ROOT=Path(os.environ.get('DND5R_ITEM_SOURCE_ROOT',Path(__file__).resolve().parents[1]))
C=build_catalog(ROOT);BOOKS={'XPHB','XDMG','EFA','TCE'}
BAG='Bag of Holding|XDMG';JUG='Alchemy Jug|XDMG';WAND='Wand of Magic Missiles|XDMG';REFUEL='Spell-Refueling Ring|EFA';MIND='Mind Sharpener|EFA';CLOAK='Cloak of Protection|XDMG';RING='Ring of Protection|XDMG';POTION='Potion of Healing|XDMG';SCROLL='Spell Scroll (Level 1)|XDMG'

def growth(level):
 out=[]
 for lv in range(1,level+1):
  row={'artificer_level':lv,'learn':[],'replace':[]}
  if lv==2:row['learn']=[BAG,JUG,'Repeating Shot|EFA','+1 Weapon|XDMG']
  if lv==6:row.update(learn=[WAND],replace=[['Repeating Shot|EFA',REFUEL]])
  if lv==7:row['replace']=[['+1 Weapon|XDMG',MIND]]
  if lv==10:row['learn']=[CLOAK]
  if lv==14:row['learn']=[RING]
  if lv==18:row['learn']=['+1 Armor|XDMG']
  out.append(row)
 return out

def make(level=6,**kwargs):
 actors={'a':{'id':'a','hp':30,'position':'camp','artificer_level':level,'class_source':'EFA','plan_history':growth(level),'held_tools':["Tinker's Tools|XPHB"],
       'skills':['arcana'],'tool_proficiencies':["Woodcarver's Tools|XPHB","Herbalism Kit|XPHB","Tinker's Tools|XPHB"],
       'tools_available':["Woodcarver's Tools|XPHB","Herbalism Kit|XPHB","Tinker's Tools|XPHB"],'spellcaster':True,'money_cp':100000,
       'slot_pools':{'first':{'rank':1,'available':4,'maximum':4},'second':{'rank':2,'available':2,'maximum':2}}},
         'b':{'id':'b','hp':20,'position':'camp','artificer_level':0,'skills':[],'money_cp':0}}
 return InventoryAudit(C,actors,allowed_item_sources=BOOKS,species_fingerprint='unchanged-source-species',
        dawn_events={'d'+str(i):i*86400 for i in range(1,20)},**kwargs)

def rest(a,items,*,actor='a',start=0,name='r1',attune=()):
 a.complete_long_rest(actor,name,start=start,finish=start+28800,slept_hours=6,light_hours=2,started_hp=a.actors[actor]['hp'],start_state_ref='fixture:rest-start:'+str(start),
    creations=[{'id':i,'plan':p,'attune':i in attune,'prerequisites_verified':True} for i,p in items])

def receipt(a,name,channel,actor='a'):return {'id':name,'channel':channel,'actor':actor,'at':a.now}
def external(a,item_id,definition,holder='a',**kwargs):
 if C['reviewed_items'][definition]['charges'] is not None:kwargs.setdefault('instance_state',{'charges':C['reviewed_items'][definition]['charges']})
 return a.acquire(item_id,definition,'dm-award',holder=holder,acquisition_receipt_id='take-'+item_id,award_id='award-'+item_id,source_ref='fixture:actual-award',**kwargs)

class SourceAndBudgets(unittest.TestCase):
 def test_nonaction_creation_has_pinned_condition_boundary(self):
  self.assertFalse(C['frequencies']['rmi_creation']['action_required']);self.assertFalse(C['frequencies']['rmi_creation']['instant_attunement_action_required'])
  for key in ['incapacitated','unconscious']:
   idx=copy.deepcopy(C['sources']);idx['records'][key]['sha256']='0'*64
   with self.assertRaises(Invalid):read_sources(ROOT,idx)
 def test_source_changes_fail_closed(self):
  idx=copy.deepcopy(C['sources']);idx['records']['awards']['sha256']='0'*64
  with self.assertRaises(Invalid):read_sources(ROOT,idx)
  idx=copy.deepcopy(C['sources']);idx['records']['awards']['path']='homebrews/private.json'
  with self.assertRaises(Invalid):read_sources(ROOT,idx)
 def test_party_totals_not_each_character_or_each_day(self):
  self.assertEqual([party_guidance(C,l)['total'] for l in [1,5,11,17]],[11,34,30,25])
  self.assertEqual(sum(sum(x.values()) for x in C['party_tier_awards'].values()),100)
  self.assertEqual(party_guidance(C,1)['overstock_placement'],14)
  self.assertIsNone(party_guidance(C,1)['discovery_probability'])
  self.assertEqual(party_guidance(C,5,module_ref='source:module')['automatic_items'],[])
 def test_high_level_start_is_a_separate_selected_new_campaign_guide(self):
  self.assertEqual(starting_guidance(C,5,die=4,new_campaign=True,dm_selected=True)['gp'],600)
  self.assertEqual(starting_guidance(C,5,die=4,new_campaign=True,dm_selected=True)['items'],{'common':1,'uncommon':1})
  self.assertEqual(starting_guidance(C,5,die=4,dm_selected=True)['items'],{})
  self.assertFalse(starting_guidance(C,5,new_campaign=True,dm_selected=True,module_initial=['module-item'])['generic_added'])
  with self.assertRaises(Invalid):starting_guidance(C,5,new_campaign=True,dm_selected=True)
 def test_cumulative_reward_and_origin_are_not_current_stock(self):
  b=AwardTracker(C)
  self.assertFalse(b.record('own',rarity='uncommon',level=6,creation_origin='class-rmi',acquisition_channel='self-rmi',source_ref='replicate')['new_award'])
  self.assertTrue(b.record('npc',rarity='uncommon',level=6,creation_origin='class-rmi',acquisition_channel='external-npc-gift',source_ref='module:npc')['new_award'])
  self.assertFalse(b.record('npc',rarity='uncommon',level=6,creation_origin='class-rmi',acquisition_channel='module-loot',source_ref='handoff')['new_award'])
  self.assertEqual(b.used[2]['uncommon'],1)
  for i in range(6):b.record('common'+str(i),rarity='common',level=1,creation_origin='treasure',acquisition_channel='dm-award',source_ref='source:loot')
  r=b.record('next',rarity='common',level=1,creation_origin='treasure',acquisition_channel='dm-award',source_ref='source:loot')
  self.assertEqual(r['record']['allocated_tier'],2)
 def test_books_dates_and_actual_access_are_distinct(self):
  with self.assertRaises(Gap):require_book_access('EFA',sample_date='2025-11-29',allowed_sources=BOOKS,publications=C['publications'])
  q=require_book_access('EFA',sample_date='2025-11-29',allowed_sources=BOOKS,publications=C['publications'],early_access={'EFA':{'available_from':'2025-11-25','source_ref':'official:early-access'}})
  self.assertIn('early',q['basis'])
  with self.assertRaises(Invalid):eligible_plan(C,'Spellwrought Tattoo (1st Level)|TCE',2,{'EFA','XDMG'})
 def test_eligibility_is_not_acquisition_or_effect_binding(self):
  self.assertTrue(eligible_plan(C,'Cap of Water Breathing|XDMG',2,BOOKS));self.assertNotIn('Cap of Water Breathing|XDMG',C['reviewed_items'])
  self.assertTrue(eligible_plan(C,BAG,2,BOOKS));self.assertFalse(eligible_plan(C,POTION,20,BOOKS));self.assertFalse(eligible_plan(C,SCROLL,20,BOOKS))
  self.assertFalse(eligible_plan(C,WAND,2,BOOKS));self.assertTrue(eligible_plan(C,WAND,6,BOOKS))
  self.assertFalse(eligible_plan(C,CLOAK,6,BOOKS));self.assertTrue(eligible_plan(C,CLOAK,10,BOOKS))
  self.assertTrue(eligible_plan(C,'Spellwrought Tattoo (1st Level)|TCE',2,BOOKS))
  with self.assertRaises(Invalid):eligible_plan(C,'Spellwrought Tattoo (1st Level)|TCE',2,BOOKS,wildcard_item_sources={'XDMG'})
  self.assertTrue(eligible_plan(C,'Manifold Tool|EFA',2,BOOKS,wildcard_item_sources={'XDMG'}))
  with self.assertRaises(Gap):eligible_plan(C,'Unreviewed Rare Thing|PARTNER',20,BOOKS)
 def test_growth_keeps_actual_learning_windows(self):
  q=audit_plan_growth(C,growth(14),BOOKS,expected_level=14);self.assertEqual(len(q['known']),7)
  bad=growth(6);bad[-1]['replace']=[['Repeating Shot|EFA',REFUEL],['+1 Weapon|XDMG',MIND]]
  with self.assertRaises(Invalid):audit_plan_growth(C,bad,BOOKS,expected_level=6)
  with self.assertRaises(Gap):audit_plan_growth(C,growth(2),BOOKS,expected_level=6)
  self.assertEqual([attunement_limit(x) for x in [1,10,14,18]],[3,4,5,6])
 def test_craft_costs_and_helper_scope(self):
  q=craft_quote(C,rarity='rare',category='armor',base_item_gp=1500,subclass='Armorer|EFA')
  self.assertEqual(q['total_gp'],3500);self.assertEqual(q['work_hours'],200)
  self.assertEqual(craft_quote(C,rarity='uncommon',category='wand',base_item_gp=0,assistants=1)['work_hours'],40)
  for route in ['healing-potion','spell-scroll']:
   args={'route':route,'spell_level':1}
   with self.assertRaises(Gap):craft_quote(C,assistants=1,**args)
   with self.assertRaises(Invalid):craft_quote(C,assistants=.5,**args)
  with self.assertRaises(Gap):craft_quote(C,rarity='rare',category='armor',subclass='Armorer|TCE')
  self.assertIsNone(craft_quote(C,rarity='uncommon',category='wand')['total_gp'])
 def test_scroll_value_scribing_and_copying_are_different(self):
  self.assertEqual(craft_quote(C,route='spell-scroll',spell_level=3)['raw_material_gp'],150)
  self.assertEqual(market_reference(C,rarity='uncommon',spell_level=3,base_item_gp=0)['reference_gp'],300)
  self.assertFalse(market_reference(C,rarity='uncommon',spell_level=3,base_item_gp=0)['purchase_authorized'])
  q=wizard_copy_quote(3,can_prepare_level=True,source_is_scroll=True);self.assertEqual((q['hours'],q['gp']),(6,150));self.assertFalse(q['automatically_prepared'])
  self.assertEqual(wizard_copy_quote(3,can_prepare_level=True,already_own=True)['gp'],30)
  self.assertFalse(scroll_disposition('cast','interrupted')['magic_expended'])
  self.assertEqual(scroll_disposition('copy','failed-check')['physical'],'destroyed')
  self.assertFalse(scroll_disposition('copy','failed-check')['book_entry'])

 def test_configuration_has_no_species_change_no_future_choices_and_no_automatic_items(self):
  spec={'species_fingerprint':'fixed','fixed_species_fingerprint':'fixed','class_source':'EFA','allowed_class_sources':['EFA'],
        'allowed_item_sources':list(BOOKS),'sample_date':'2026-12-10','selection_mode':'new-character-reconstruction','plan_history':growth(6),'artificer_level':6}
  q=audit_configuration(C,spec);self.assertEqual(q['items_granted'],[]);self.assertFalse(q['native_execution_bound'])
  spec['selection_mode']='actual-campaign-history'
  with self.assertRaises(Gap):audit_configuration(C,spec)
  for row in spec['plan_history']:row['selected_on']='2027-01-01'
  with self.assertRaises(Invalid):audit_configuration(C,spec)

class InventoryProtocol(unittest.TestCase):
 def test_external_level_event_gap_is_not_a_raw_action_prohibition(self):
  a=make();before_time=a.now;a.gain_artificer_level('a')
  self.assertEqual(a.actors['a']['artificer_level'],7);self.assertEqual(a.now,before_time);self.assertEqual(a.receipts,set())
  for change in [{'incapacitated':True,'conscious':True},{'hp':None},{'hp':0},{'dead':True},{'unconscious':True},{'conscious':False}]:
   a=make();a.actors['a'].update(change);before=a.snapshot()
   with self.assertRaisesRegex(Gap,'externally certified level gain'):a.gain_artificer_level('a')
   self.assertEqual(a.snapshot(),before)
 def test_conscious_generic_incapacitated_can_create_and_instantly_attune(self):
  a=make();a.actors['a'].update(incapacitated=True,unconscious=False,conscious=True)
  rest(a,[('bag',BAG),('ring',REFUEL)],attune=['ring'])
  self.assertEqual(a.now,28800);self.assertEqual(a.items['ring']['attuned_to'],'a')
  self.assertEqual(a.items['ring']['created_at'],28800);self.assertEqual(a.actors['a']['hp'],30)
  self.assertTrue(a.actors['a']['incapacitated']);self.assertEqual(a.actors['a']['held_tools'],["Tinker's Tools|XPHB"])
  self.assertEqual(a.external_awards,{});self.assertEqual(a.receipts,set());self.assertFalse(a.execution_bound)
 def test_nonaction_creation_needs_conscious_state_not_just_generic_incapacitated(self):
  for extra,error in [({},Gap),({'unconscious':True,'conscious':False},Invalid),({'conscious':False},Invalid),({'dead':True,'unconscious':False},Invalid)]:
   a=make();a.actors['a'].update(incapacitated=True,**extra);before=a.snapshot()
   with self.assertRaises(error):rest(a,[('ring',REFUEL)],attune=['ring'])
   self.assertEqual(a.snapshot(),before)
 def test_nonaction_creation_still_requires_actual_tools(self):
  for held,error in [(None,Gap),([],Invalid)]:
   a=make();a.actors['a'].update(incapacitated=True,unconscious=False,held_tools=held);before=a.snapshot()
   with self.assertRaises(error):rest(a,[('bag',BAG)])
   self.assertEqual(a.snapshot(),before)
 def test_nonaction_creation_does_not_reopen_instant_or_ordinary_attunement(self):
  a=make();a.actors['a'].update(incapacitated=True,unconscious=False);rest(a,[('ring',REFUEL)])
  before=a.snapshot()
  with self.assertRaises(Invalid):a.attune('a','ring',instant_creation=True,prerequisites_verified=True)
  self.assertEqual(a.snapshot(),before)
  with self.assertRaises(Gap):a.attune('a','ring',rest_seconds=3600,physical_contact=True,prerequisites_verified=True)
  self.assertEqual(a.snapshot(),before)
 def test_nonaction_creation_does_not_allow_magic_or_bonus_actions(self):
  a=make();rest(a,[('wand',WAND),('jug',JUG)]);a.hold('a','wand',free_hands=1)
  a.actors['a'].update(incapacitated=True,unconscious=False);before=a.snapshot()
  actions=[lambda:a.spend_charges('a','wand',1,receipt(a,'wand','magic')),
    lambda:a.tinker_charge('a','wand','first',receipt(a,'charge','bonus'),distance=0),
    lambda:a.drain('a','jug',receipt(a,'drain','bonus'),distance=0),
    lambda:a.transmute('a','jug',WAND,receipt(a,'change','magic'),distance=0)]
  for operation in actions:
   with self.assertRaises(Invalid):operation()
   self.assertEqual(a.snapshot(),before)
 def test_atomic_creation_window_and_no_same_time_reopen(self):
  a=make();rest(a,[('bag',BAG),('wand',WAND),('ring',REFUEL)],attune=['ring'])
  self.assertEqual(len(a.items),3);self.assertEqual(a.external_awards,{})
  self.assertEqual(a.items['ring']['attuned_to'],'a')
  before=a.snapshot()
  with self.assertRaises(Invalid):a.create_rmi('a','r1','later',JUG)
  self.assertEqual(a.snapshot(),before)
  with self.assertRaises(Invalid):a.complete_long_rest('a','r2',start=28800,finish=57600,slept_hours=6,light_hours=2)
 def test_rest_start_hp_is_not_defaulted_or_overridden(self):
  a=make();a.actors['a']['hp']=0;a.actors['a']['drain_used']=True;before=a.snapshot()
  with self.assertRaises(Invalid):a.complete_long_rest('a','r',start=0,finish=28800,slept_hours=8,light_hours=0)
  self.assertEqual(a.snapshot(),before)
  with self.assertRaises(Invalid):a.complete_long_rest('a','r',start=0,finish=28800,slept_hours=8,light_hours=0,started_hp=1,start_state_ref='claimed')
  self.assertEqual(a.snapshot(),before)
  b=make();b.advance(1000)
  with self.assertRaises(Gap):b.complete_long_rest('a','past',start=0,finish=28800,slept_hours=8,light_hours=0)
 def test_rest_duration_composition_is_finite_nonnegative_and_consistent(self):
  a=make();a.actors['a']['drain_used']=True;before=a.snapshot()
  for sleep,light in [(100,0),(6,-1),(float('nan'),2),(float('inf'),0),(6,0)]:
   with self.assertRaises(Invalid):a.complete_long_rest('a','r',start=0,finish=28800,slept_hours=sleep,light_hours=light)
   self.assertEqual(a.snapshot(),before)
  with self.assertRaises(Gap):a.complete_long_rest('a','r',start=0,finish=32400,slept_hours=7,light_hours=2,interruptions=1)
  self.assertEqual(a.snapshot(),before)
  a.complete_long_rest('a','valid',start=0,finish=28800,slept_hours=8,light_hours=0);self.assertFalse(a.actors['a']['drain_used'])
 def test_invalid_second_creation_rolls_back_whole_batch(self):
  a=make();before=a.snapshot()
  with self.assertRaises(Gap):rest(a,[('bag',BAG),('abstract','+1 Weapon|XDMG')])
  self.assertEqual(a.snapshot(),before)
  rest(a,[('bag',BAG),('jug',JUG)]);self.assertEqual(len(a.items),2)
 def test_no_unknown_plans_or_no_tools(self):
  a=make();a.actors['a']['held_tools']=[];before=a.snapshot()
  with self.assertRaises(Invalid):rest(a,[('bag',BAG)])
  self.assertEqual(a.snapshot(),before)
  a=make()
  with self.assertRaises(Invalid):rest(a,[('cloak',CLOAK)])
 def test_oldest_vanishes_contents_follow_current_holder_not_creator(self):
  a=make(level=2);rest(a,[('bag',BAG),('jug',JUG)])
  external(a,'potion',POTION);a.put_in('potion','bag',weight_lb=.5,volume_ft3=.01,co_located=True)
  a.transfer('bag','b',from_holder='a',co_located=True);a.actors['b']['position']='cave'
  a.dawn('d1',at=86400,rolls={});rest(a,[('newbag',BAG)],start=86400,name='r2')
  self.assertFalse(a.items['bag']['active']);self.assertIsNone(a.items['potion']['holder']);self.assertEqual(a.items['potion']['location'],'cave')
  self.assertEqual(len(a.external_awards),1)
 def test_module_stage_loot_priority_and_instance_transfer(self):
  module={'ref':'module:test','stages':['entry','vault'],'loot':{'loot':{'definition':WAND,'source_ref':'module:chest','available_stage':'vault'}}}
  a=make(module=module);a.stage_to('entry',at=0,species_fingerprint='unchanged-source-species');before=a.snapshot()
  with self.assertRaises(Invalid):a.acquire('loot',WAND,'module-loot',holder='a',source_ref='module:chest',award_id='aw',acquisition_receipt_id='acq',instance_state={'charges':3})
  self.assertEqual(a.snapshot(),before)
  with self.assertRaises(Gap):external(a,'generic',WAND)
  a.stage_to('vault',at=6,species_fingerprint='unchanged-source-species');a.acquire('loot',WAND,'module-loot',holder='a',source_ref='module:chest',award_id='aw',acquisition_receipt_id='acq',instance_state={'charges':3})
  a.transfer('loot','b',from_holder='a',co_located=True);self.assertEqual(len(a.external_awards),1)
  with self.assertRaises(Invalid):a.stage_to('next',at=12,species_fingerprint='changed-species')
 def test_external_npc_rmi_is_an_external_gain_but_not_the_receivers_feature(self):
  a=make();a.register_external_creator('npc','source:npc-rmi')
  a.acquire('loan',WAND,'external-npc-gift',holder='a',source_ref='source:npc-gift',award_id='gift',acquisition_receipt_id='take',creation_origin='class-rmi',creator='npc',rmi_plan=WAND,instance_state={'charges':3})
  self.assertEqual(len(a.external_awards),1);self.assertEqual(a.items['loan']['creation_origin'],'class-rmi')
  with self.assertRaises(Invalid):a.tinker_charge('a','loan','first',receipt(a,'bad','bonus'),distance=0)
  a.transfer('loan','b',from_holder='a',co_located=True);self.assertEqual(a.items['loan']['first_party_acquisition_id'],'take');self.assertEqual(len(a.external_awards),1)
 def test_own_wand_sharing_spends_same_charges_and_stage_does_not_refill(self):
  a=make();rest(a,[('w',WAND)]);a.hold('a','w',free_hands=1);a.spend_charges('a','w',3,receipt(a,'cast-a','magic'))
  a.transfer('w','b',from_holder='a',co_located=True);a.hold('b','w',free_hands=1);a.spend_charges('b','w',3,receipt(a,'cast-b','magic','b'))
  a.stage_to('later',at=28806,species_fingerprint='unchanged-source-species');self.assertEqual(a.items['w']['charges'],1)
  self.assertEqual(a.items['w']['creator'],'a');self.assertEqual(a.external_awards,{})
 def test_dawn_is_separate_and_atomic_with_invalid_later_roll(self):
  a=make(level=7);rest(a,[('w',WAND),('m',MIND)])
  a.items['w']['charges']=1;a.items['m']['charges']=0;before=a.snapshot()
  with self.assertRaises(Invalid):a.dawn('d1',at=86400,rolls={'w':6,'m':0})
  self.assertEqual(a.snapshot(),before)
  a.dawn('d1',at=86400,rolls={'w':6,'m':4});self.assertEqual(a.items['w']['charges'],7);self.assertEqual(a.items['m']['charges'],4)
  with self.assertRaises(Invalid):a.dawn('d1',at=86400,rolls={'w':6,'m':4})
  with self.assertRaises(Gap):a.dawn('invented',at=86401,rolls={'w':6,'m':4})
 def test_charge_drain_and_expiring_created_slot(self):
  a=make();rest(a,[('w',WAND),('bag',BAG)]);a.hold('a','w',free_hands=1);a.spend_charges('a','w',3,receipt(a,'cast','magic'))
  a.tinker_charge('a','w','second',receipt(a,'charge','bonus'),distance=5)
  self.assertEqual(a.items['w']['charges'],6);self.assertEqual(a.actors['a']['slot_pools']['second']['available'],1)
  pool=a.drain('a','bag',receipt(a,'drain','bonus'),distance=5);self.assertEqual(a.actors['a']['slot_pools'][pool]['rank'],2)
  with self.assertRaises(Invalid):a.drain('a','w',receipt(a,'drain-again','bonus'),distance=0)
  a.dawn('d1',at=86400,rolls={'w':1});a.spend_charges('a','w',1,receipt(a,'after-dawn','magic'))
  rest(a,[],start=86406,name='r2');self.assertTrue(a.actors['a']['slot_pools'][pool]['expired']);self.assertEqual(a.items['w']['charges'],6)
  with self.assertRaises(Gap):a.tinker_charge('a','w','second',receipt(a,'stale-base-slot','bonus'),distance=0)
  a.reconcile_slot_recovery('a','second',available=2,source_receipt_id='native:rest-slot-recovery');self.assertEqual(a.actors['a']['slot_pools']['second']['available'],2)
 def test_ordinary_craft_and_daily_ring_are_not_rmi_charge_sources(self):
  a=make();external(a,'external-wand',WAND);external(a,'ring',REFUEL)
  with self.assertRaises(Invalid):a.tinker_charge('a','external-wand','first',receipt(a,'charge','bonus'),distance=0)
  with self.assertRaises(Invalid):a.tinker_charge('a','ring','first',receipt(a,'charge-ring','bonus'),distance=0)
  a.hold('a','ring',free_hands=1)
  with self.assertRaises(Gap):a.spend_charges('a','ring',1,receipt(a,'wrong-action','magic'))
 def test_attunement_holder_and_prerequisite_are_separate(self):
  a=make();rest(a,[('ring',REFUEL)],attune=['ring']);a.transfer('ring','b',from_holder='a',co_located=True)
  self.assertEqual(a.items['ring']['attuned_to'],'a')
  with self.assertRaises(Invalid):a.attune('b','ring',rest_seconds=3600,physical_contact=True,prerequisites_verified=True)
  external(a,'cloak',CLOAK,holder='b')
  with self.assertRaises(Invalid):a.attune('b','cloak',rest_seconds=3600,physical_contact=True,identified_same_rest=True,prerequisites_verified=True)
  a.attune('b','cloak',rest_seconds=3600,physical_contact=True,prerequisites_verified=True)
  external(a,'othercloak',CLOAK,holder='b')
  with self.assertRaises(Invalid):a.attune('b','othercloak',rest_seconds=3600,physical_contact=True,prerequisites_verified=True)
 def test_same_timestamp_does_not_grant_late_instant_attunement(self):
  a=make();rest(a,[('ring',REFUEL)])
  with self.assertRaises(Invalid):a.attune('a','ring',instant_creation=True,prerequisites_verified=True)
 def test_transmute_preserves_age_changes_generation_and_stamped_plan_anchor(self):
  a=make(level=7);rest(a,[('jug',JUG)]);age=a.items['jug']['creation_order']
  a.transmute('a','jug',WAND,receipt(a,'transmute','magic'),distance=5)
  self.assertEqual(a.items['jug']['created_plan'],JUG);self.assertEqual(a.items['jug']['current_plan'],WAND);self.assertEqual(a.items['jug']['creation_order'],age);self.assertEqual(a.items['jug']['generation'],1)
  a.gain_artificer_level('a',replace=[[JUG,'+1 Armor|XDMG']]);self.assertTrue(a.items['jug']['active'])
  a.gain_artificer_level('a',replace=[[WAND,JUG]]);self.assertFalse(a.items['jug']['active'])
 def test_transmute_parameterized_item_cannot_bypass_creation_gap(self):
  a=make();rest(a,[('jug',JUG)]);before=a.snapshot()
  with self.assertRaises(Gap):a.transmute('a','jug','+1 Weapon|XDMG',receipt(a,'bad','magic'),distance=0)
  self.assertEqual(a.snapshot(),before)
 def test_death_delay_not_immediate_and_bad_second_die_is_atomic(self):
  a=make();rest(a,[('bag',BAG),('w',WAND)]);external(a,'p',POTION);a.put_in('p','bag',weight_lb=.5,volume_ft3=.01,co_located=True);a.transfer('bag','b',from_holder='a',co_located=True);a.actors['b']['position']='cave'
  before=a.snapshot()
  with self.assertRaises(Invalid):a.creator_died('a',delay_rolls={'bag':1,'w':0})
  self.assertEqual(a.snapshot(),before)
  a.creator_died('a',delay_rolls={'bag':1,'w':4});self.assertTrue(a.items['bag']['active']);due=a.items['bag']['death_expiry']
  a.dawn('d1',at=86400,rolls={'w':1});a.advance(due-1);self.assertTrue(a.items['bag']['active']);a.advance(due);self.assertFalse(a.items['bag']['active']);self.assertTrue(a.items['w']['active']);self.assertEqual(a.items['p']['location'],'cave')
 def test_dead_actor_active_operations_are_refused(self):
  a=make(level=7);rest(a,[('w',WAND),('ring',REFUEL),('jug',JUG)]);a.hold('a','w',free_hands=1);a.creator_died('a',delay_rolls={'w':4,'ring':4,'jug':4});before=a.snapshot()
  actions=[lambda:a.attune('a','ring',rest_seconds=3600,physical_contact=True,prerequisites_verified=True),lambda:a.spend_charges('a','w',1,receipt(a,'use','magic')),lambda:a.tinker_charge('a','w','first',receipt(a,'charge','bonus'),distance=0),lambda:a.drain('a','jug',receipt(a,'drain','bonus'),distance=0),lambda:a.transmute('a','jug',MIND,receipt(a,'transmute','magic'),distance=0)]
  for op in actions:
   with self.assertRaises(Invalid):op()
   self.assertEqual(a.snapshot(),before)
 def test_ground_location_capacity_and_extradimensional_nesting(self):
  a=make();a.acquire('bag',BAG,'dm-award',location='camp',source_ref='fixture:bag',award_id='a1',acquisition_receipt_id='t1');a.acquire('p',POTION,'dm-award',location='cave',source_ref='fixture:p',award_id='a2',acquisition_receipt_id='t2')
  with self.assertRaises(Invalid):a.put_in('p','bag',weight_lb=.5,volume_ft3=.01,co_located=True)
  b=make();external(b,'bag',BAG);external(b,'bag2',BAG);before=b.snapshot()
  with self.assertRaises(Gap):b.put_in('bag2','bag',weight_lb=5,volume_ft3=8,co_located=True)
  self.assertEqual(b.snapshot(),before);external(b,'p',POTION)
  with self.assertRaises(Invalid):b.put_in('p','bag',weight_lb=501,volume_ft3=.01,co_located=True)
 def test_retrieve_and_consumption_do_not_refund_the_award(self):
  a=make();rest(a,[('bag',BAG)]);external(a,'p',POTION);a.put_in('p','bag',weight_lb=.5,volume_ft3=.01,co_located=True)
  with self.assertRaises(Invalid):a.hold('a','p',free_hands=1)
  a.retrieve('a','p',receipt(a,'retrieve','utilize'));a.hold('a','p',free_hands=1);hp=a.actors['b']['hp'];a.consume_healing_potion('a','p',receipt(a,'drink','bonus'),recipient='b',distance=5)
  self.assertFalse(a.items['p']['active']);self.assertEqual(len(a.external_awards),1);self.assertEqual(a.actors['b']['hp'],hp);self.assertFalse(a.execution_bound)
 def test_market_and_unbound_build_gifts_do_not_materialize_from_a_wishlist(self):
  a=make();before=a.snapshot()
  for origin in ['purchase','background-grant','feat-grant']:
   with self.assertRaises(Gap):a.acquire('wish',CLOAK,origin,holder='a',source_ref='planned:future',acquisition_receipt_id='wish')
   self.assertEqual(a.snapshot(),before)

 def test_external_acquisition_preserves_charges_and_original_npc_death_timer(self):
  a=make();a.register_external_creator('npc','source:npc-rmi');a.creator_died('npc',delay_rolls={});a.advance(1000);before=a.snapshot()
  with self.assertRaises(Gap):a.acquire('w',WAND,'external-npc-gift',holder='a',source_ref='source:gift',award_id='gift',acquisition_receipt_id='gain',creation_origin='class-rmi',creator='npc',rmi_plan=WAND,instance_state={'charges':2})
  self.assertEqual(a.snapshot(),before)
  a.acquire('w',WAND,'external-npc-gift',holder='a',source_ref='source:gift',award_id='gift',acquisition_receipt_id='gain',creation_origin='class-rmi',creator='npc',rmi_plan=WAND,instance_state={'charges':2,'death_roll':1,'death_expiry':86400})
  self.assertEqual(a.items['w']['charges'],2);a.dawn('d1',at=86400,rolls={});a.advance(100000);self.assertFalse(a.items['w']['active'])
  retirement=next(e for e in a.events if e['kind']=='item-retired');self.assertEqual(retirement['at'],86400);self.assertEqual(len(a.external_awards),1)
 def test_unknown_acquired_charges_do_not_default_to_full(self):
  a=make();before=a.snapshot()
  with self.assertRaises(Gap):a.acquire('w',WAND,'dm-award',holder='a',source_ref='source:wand',award_id='gift',acquisition_receipt_id='gain')
  self.assertEqual(a.snapshot(),before)

 def test_cannot_skip_known_dawn_then_act_on_stale_charges(self):
  a=make();rest(a,[('w',WAND)]);a.hold('a','w',free_hands=1);a.spend_charges('a','w',3,receipt(a,'use','magic'))
  before=a.snapshot()
  with self.assertRaises(Gap):a.advance(90000)
  self.assertEqual(a.snapshot(),before)
  a.advance(86400)
  with self.assertRaises(Gap):a.spend_charges('a','w',1,receipt(a,'stale','magic'))
  a.dawn('d1',at=86400,rolls={'w':1});self.assertEqual(a.items['w']['charges'],6)

 def test_transmute_updates_each_current_source_and_keeps_original_provenance(self):
  a=make(level=7);rest(a,[('shape',JUG)]);birth=copy.deepcopy(a.items['shape'])
  a.transmute('a','shape',WAND,receipt(a,'to-wand','magic'),distance=0)
  q=a.items['shape'];self.assertEqual(q['definition_source'],C['sources']['records'][WAND])
  self.assertEqual(q['original_definition'],JUG);self.assertEqual(q['original_definition_source'],C['sources']['records'][JUG])
  self.assertEqual(q['original_source_scope'],'creation');self.assertEqual(q['creation_order'],birth['creation_order'])
  self.assertEqual(q['created_plan'],JUG);self.assertEqual(q['current_plan'],WAND)
  event=next(e for e in a.events if e['kind']=='transmuted');self.assertEqual(event['from_source'],C['sources']['records'][JUG]);self.assertEqual(event['to_source'],C['sources']['records'][WAND])
  a.dawn('d1',at=86400,rolls={'shape':1});rest(a,[],start=86400,name='r2')
  a.transmute('a','shape',BAG,receipt(a,'to-bag','magic'),distance=0)
  q=a.items['shape'];self.assertEqual(q['generation'],2);self.assertEqual(q['definition_source'],C['sources']['records'][BAG])
  self.assertEqual(q['original_definition_source'],birth['definition_source']);self.assertEqual(q['id'],'shape')
 def test_duplicate_external_death_cannot_extend_later_acquired_item_lifetime(self):
  a=make();a.register_external_creator('npc','source:npc-rmi');a.creator_died('npc',delay_rolls={});a.advance(1000);before=a.snapshot()
  with self.assertRaises(Invalid):a.creator_died('npc',delay_rolls={})
  self.assertEqual(a.snapshot(),before);self.assertEqual(a.external_creators['npc']['death_at'],0)
  args=dict(holder='a',source_ref='source:old-npc-item',award_id='gift',acquisition_receipt_id='gain',creation_origin='class-rmi',creator='npc',rmi_plan=WAND)
  with self.assertRaises(Gap):a.acquire('old',WAND,'external-npc-gift',instance_state={'charges':1,'created_at':-100,'death_roll':1,'death_expiry':87400},**args)
  self.assertEqual(a.snapshot(),before)
  a.acquire('old',WAND,'external-npc-gift',instance_state={'charges':1,'created_at':-100,'death_roll':1,'death_expiry':86400},**args)
  self.assertEqual(a.items['old']['death_expiry'],86400);a.dawn('d1',at=86400,rolls={});self.assertFalse(a.items['old']['active'])
 def test_repeated_death_and_unbound_revival_do_not_mint_another_grace_period(self):
  for actor in ['a','npc']:
   a=make()
   if actor=='npc':a.register_external_creator(actor,'source:npc-rmi')
   a.creator_died(actor,delay_rolls={});a.advance(1000);before=a.snapshot()
   with self.assertRaises(Invalid):a.creator_died(actor,delay_rolls={})
   self.assertEqual(a.snapshot(),before)
   state=a.actors[actor] if actor in a.actors else a.external_creators[actor]
   # Even a newly supplied alive state cannot stand in for a bound revival /
   # second-death lifecycle. This is a declaration boundary, not a revive effect.
   state['dead']=False;before=a.snapshot()
   with self.assertRaises(Gap):a.creator_died(actor,delay_rolls={})
   self.assertEqual(a.snapshot(),before)
   state=a.actors[actor] if actor in a.actors else a.external_creators[actor]
   self.assertEqual(state['death_at'],0)

class CraftEvidence(unittest.TestCase):
 def test_gold_time_preparation_and_one_claim(self):
  a=make();job=CraftAudit(C,WAND,a,'a',tool="Woodcarver's Tools|XPHB",base_item_gp=0,required_spells=['Magic Missile|XPHB'])
  before=a.actors['a']['money_cp'];job.fund('materials',materials_available=True);self.assertEqual(a.actors['a']['money_cp'],before-20000)
  with self.assertRaises(Invalid):job.work('bad',start=0,end=28800,prepared_spells=[])
  self.assertEqual(job.seconds,0)
  for day in range(10):
   if day:a.dawn('d'+str(day),at=day*86400,rolls={})
   job.work('work'+str(day),start=day*86400,end=day*86400+28800,prepared_spells=['Magic Missile|XPHB'])
  self.assertTrue(job.complete);self.assertEqual(a.now,9*86400+28800)
  a.acquire('crafted',WAND,'ordinary-craft',holder='a',source_ref='ordinary_magic_craft',acquisition_receipt_id='craft-complete',craft_audit=job)
  with self.assertRaises(Gap):a.acquire('duplicate',WAND,'ordinary-craft',holder='a',source_ref='ordinary_magic_craft',acquisition_receipt_id='craft-again',craft_audit=job)
  self.assertEqual(a.items['crafted']['creation_origin'],'ordinary-craft')
  with self.assertRaises(Invalid):a.tinker_charge('a','crafted','first',receipt(a,'not-rmi','bonus'),distance=0)
 def test_phb_recipe_does_not_inherit_arcana_or_wrong_tool_constraints(self):
  a=make();a.actors['a']['skills']=[]
  potion=CraftAudit(C,POTION,a,'a',tool='Herbalism Kit|XPHB',base_item_gp=0,route='healing-potion')
  self.assertEqual(potion.quote['work_hours'],8)
  with self.assertRaises(Invalid):CraftAudit(C,WAND,a,'a',tool="Woodcarver's Tools|XPHB",base_item_gp=0,required_spells=['Magic Missile|XPHB'])
  a.actors['a']['skills']=['arcana']
  with self.assertRaises(Gap):CraftAudit(C,SCROLL,a,'a',tool=None,base_item_gp=0,required_spells=['Magic Missile|XPHB'],route='spell-scroll',spell_level=1)
  self.assertEqual(craft_quote(C,route='spell-scroll',spell_level=1)['raw_material_gp'],25)
 def test_special_recipe_is_not_a_discount_route_for_another_item(self):
  a=make();before=a.snapshot()
  with self.assertRaises(Invalid):CraftAudit(C,CLOAK,a,'a',tool='Herbalism Kit|XPHB',base_item_gp=0,route='healing-potion')
  with self.assertRaises(Invalid):CraftAudit(C,WAND,a,'a',tool=None,base_item_gp=0,required_spells=['Magic Missile|XPHB'],route='spell-scroll',spell_level=1)
  self.assertEqual(a.snapshot(),before)
 def test_ordinary_work_cannot_be_credited_again_as_a_rest(self):
  a=make();job=CraftAudit(C,POTION,a,'a',tool='Herbalism Kit|XPHB',base_item_gp=0,route='healing-potion');job.fund('m',materials_available=True);job.work('day',start=0,end=28800,prepared_spells=[])
  before=a.snapshot()
  with self.assertRaises(Gap):rest(a,[])
  self.assertEqual(a.snapshot(),before)

 def test_work_rechecks_known_tool_loss_without_refunding_materials_or_crediting_time(self):
  a=make();job=CraftAudit(C,POTION,a,'a',tool='Herbalism Kit|XPHB',base_item_gp=0,route='healing-potion')
  funds=a.actors['a']['money_cp'];job.fund('m',materials_available=True);a.actors['a']['tools_available']=[]
  before=a.snapshot();job_before=(job.seconds,list(job.windows),set(job.receipts),job.claimed)
  with self.assertRaises(Invalid):job.work('work',start=0,end=28800,prepared_spells=[])
  self.assertEqual(a.snapshot(),before);self.assertEqual((job.seconds,list(job.windows),set(job.receipts),job.claimed),job_before)
  self.assertFalse(job.complete);self.assertEqual(a.actors['a']['money_cp'],funds-2500)
  with self.assertRaises(Gap):a.acquire('p',POTION,'ordinary-craft',holder='a',source_ref='phb_craft',acquisition_receipt_id='complete',craft_audit=job)
  self.assertEqual(a.snapshot(),before)
  a.actors['a']['tools_available']=['Herbalism Kit|XPHB'];job.work('work',start=0,end=28800,prepared_spells=[])
  self.assertTrue(job.complete);a.acquire('p',POTION,'ordinary-craft',holder='a',source_ref='phb_craft',acquisition_receipt_id='complete',craft_audit=job)
  self.assertEqual(a.actors['a']['money_cp'],funds-2500)
 def test_work_rechecks_current_proficiency_and_unknown_tool_state(self):
  a=make();job=CraftAudit(C,WAND,a,'a',tool="Woodcarver's Tools|XPHB",base_item_gp=0,required_spells=['Magic Missile|XPHB']);job.fund('m',materials_available=True)
  a.actors['a']['skills']=[];before=a.snapshot()
  with self.assertRaises(Invalid):job.work('work',start=0,end=28800,prepared_spells=['Magic Missile|XPHB'])
  self.assertEqual(a.snapshot(),before);self.assertEqual(job.seconds,0)
  a.actors['a']['skills']=['arcana'];a.actors['a']['tool_proficiencies']=[];before=a.snapshot()
  with self.assertRaises(Invalid):job.work('work',start=0,end=28800,prepared_spells=['Magic Missile|XPHB'])
  self.assertEqual(a.snapshot(),before)
  a.actors['a']['tool_proficiencies']=["Woodcarver's Tools|XPHB"];del a.actors['a']['tools_available'];before=a.snapshot()
  with self.assertRaises(Gap):job.work('work',start=0,end=28800,prepared_spells=['Magic Missile|XPHB'])
  self.assertEqual(a.snapshot(),before);self.assertEqual(job.seconds,0)

if __name__=='__main__':unittest.main()
