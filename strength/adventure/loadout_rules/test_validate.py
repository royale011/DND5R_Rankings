"""Source-backed declared-history semantics; not live Actor/IO execution tests."""
from pathlib import Path
import json
import os
import unittest
from validate import Rules, Invalid, Unknown, DeclaredWindowLedger, DeclaredRitualCaster, origin_package, legacy_origin

BASE=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('DND_RULE_SOURCE_ROOT',str(BASE/'repo'))).resolve()
POLICY={'allowed_books':['XPHB'],'sample_date':'2026-12-10'}


class SourceRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.r=Rules(ROOT)

    def ledger(self,*ids):
        return DeclaredWindowLedger(self.r,{id:{'actor':'pc','rule_id':id} for id in ids})

    def level(self,cls,before):return {'id':cls+str(before+1),'actor':'pc','kind':'class-level-gained','class':cls,'before':before,'after':before+1}

    def rest(self,kind='long',id='r1'):return {'id':id,'actor':'pc','kind':kind+'-rest-finished'}

    def simple_history(self,name,last,track='ordinary'):
        pool=self.r.models[name]['pool'][0]
        candidates=[s['name']+'|'+s['source'] for s in self.r.spells.values() if s['level']==1 and self.r.on_list(s,pool)]
        events=[];used=set()
        for lv in range(1,last+1):
            n=(6 if lv==1 else 2) if track=='free-book' else self.r.opportunity(name,lv-1,lv)['new_positions']
            choices=[s for s in candidates if s not in used][:n]
            self.assertEqual(len(choices),n);used.update(choices)
            events.append({'id':'L'+str(lv),'level':lv,'add':choices,'replace':[]})
        return events

    def test_source_hashes_and_vectors(self):
        self.assertFalse(self.r.verify_sources()['runtime_authority'])
        self.assertEqual(self.r.catalog['census_identities'],559)
        self.assertEqual(len(self.r.catalog['excluded_beyond_source_career_cap']),48)

    def test_bard_growth_and_low_level_outside_choices(self):
        self.assertEqual(self.r.opportunity('Bard',9,10)['new_positions'],1)
        self.assertEqual(self.r.opportunity('Bard',9,10)['ordinary_replacements'],1)
        self.assertEqual(self.r.opportunity('Bard',11,12)['new_positions'],0)
        self.assertEqual(self.r.bard_non_bard_ceiling(10,closed_sources=True),2)
        self.assertEqual(self.r.free_growth_ceiling('Bard',9,5,closed_sources=True),3)
        history=self.simple_history('Bard',10)
        old=history[0]['add'][0]
        history[-1].update(add=['Shield|XPHB'],replace=[{'old':old,'new':'Bless|XPHB'}])
        result=self.r.history('Bard',history,POLICY,closed_sources=True)
        self.assertEqual(len(result['choices']),15)
        self.assertIn('Shield|XPHB',result['choices'])
        bad=json.loads(json.dumps(history));bad[-1]['replace'].append({'old':history[0]['add'][1],'new':'Command|XPHB'})
        with self.assertRaises(Invalid):self.r.history('Bard',bad,POLICY,closed_sources=True)
        with self.assertRaises(Unknown):self.r.history('Bard',history,POLICY)

    def test_bard_cannot_import_future_magical_secrets(self):
        h=self.simple_history('Bard',9);h[-1]['add'][0]='Shield|XPHB'
        with self.assertRaises(Invalid):self.r.history('Bard',h,POLICY,closed_sources=True)
        with self.assertRaises(Invalid):self.r.opportunity('Bard',8,10)

    def test_bard12_no_new_position(self):
        h=self.simple_history('Bard',12)
        self.assertEqual(h[-1]['add'],[])
        h[-1]['add']=['Shield|XPHB']
        with self.assertRaises(Invalid):self.r.history('Bard',h,POLICY,closed_sources=True)

    def test_wizard_real_free_book_bound_and_history(self):
        self.assertEqual(self.r.free_growth_ceiling('Wizard',5,1,track='free-book',closed_sources=True),14)
        self.assertEqual(self.r.free_growth_ceiling('Wizard',5,3,track='free-book',closed_sources=True),2)
        self.assertEqual(self.r.free_growth_ceiling('Wizard',10,1,track='free-book',closed_sources=True),24)
        self.assertEqual(self.r.free_growth_ceiling('Wizard',10,5,track='free-book',closed_sources=True),4)
        h=self.simple_history('Wizard',5,'free-book');h[-1]['add']=['Fireball|XPHB','Counterspell|XPHB']
        self.assertEqual(len(self.r.history('Wizard',h,POLICY,track='free-book',closed_sources=True)['choices']),14)
        h[-2]['add'][0]='Hypnotic Pattern|XPHB'
        with self.assertRaises(Invalid):self.r.history('Wizard',h,POLICY,track='free-book',closed_sources=True)
        with self.assertRaises(Unknown):self.r.free_growth_ceiling('Wizard',5,3,track='free-book')

    def test_one_real_declaration_per_source_rest_window(self):
        ids=['XPHB.wizard.memorize','XPHB.paladin.ordinary','XPHB.ranger.ordinary']
        for id in ids:
            ledger=self.ledger(id);event=self.rest('short' if id.endswith('memorize') else 'long')
            level=5 if id.endswith('memorize') else 1
            with self.assertRaises(Invalid):ledger.claim(id,id,event,2,class_level=level)
            ledger.claim(id,id,event,1,class_level=level)
            with self.assertRaises(Invalid):ledger.claim(id,id,event,1,class_level=level)
            with self.assertRaises(Unknown):ledger.claim(id,'made-up-source-instance',self.rest(id='r2'),1)

    def test_independent_same_rest_windows(self):
        ids=['XPHB.wizard.ordinary','XPHB.wizard.cantrips','XPHB.wizard.mastery']
        ledger=self.ledger(*ids);event=self.rest()
        ledger.claim(ids[0],ids[0],event,14,class_level=18)
        ledger.claim(ids[1],ids[1],event,1,class_level=18)
        ledger.claim(ids[2],ids[2],event,1,class_level=18)
        self.assertEqual(len(ledger.used),3)

    def test_druid_cantrip_class_level_not_rest_or_other_class(self):
        id='XPHB.druid.cantrips';ledger=self.ledger(id)
        for e in [self.rest(),self.level('Wizard',3)]:
            with self.assertRaises(Invalid):ledger.claim(id,id,e,1)
        ledger.claim(id,id,self.level('Druid',3),1)

    def test_magic_initiate_single_shared_instance_budget(self):
        id='XPHB.feat.magic-initiate';ledger=self.ledger(id)
        e={'id':'character5','actor':'pc','kind':'character-level-gained','before':4,'after':5}
        self.r.magic_initiate_change('Guidance|XPHB','Resistance|XPHB','Cleric',POLICY)
        ledger.claim(id,id,e,1)
        with self.assertRaises(Invalid):ledger.claim(id,id,e,1)
        with self.assertRaises(Invalid):self.r.magic_initiate_change('Guidance|XPHB','Bless|XPHB','Cleric',POLICY)
        with self.assertRaises(Invalid):self.r.magic_initiate_change('Light|XPHB','Mage Hand|XPHB','Cleric',POLICY,requested_list='Wizard')
        with self.assertRaises(Invalid):self.r.magic_initiate_change('Light|XPHB','Resistance|XPHB','Cleric',POLICY,chosen_ability='Wisdom',requested_ability='Charisma')

    def test_tome_excludes_other_source_known_cantrips(self):
        choice=['Guidance|XPHB','Mage Hand|XPHB','True Strike|XPHB','Detect Magic|XPHB','Find Familiar|XPHB']
        self.r.tome(choice,[],POLICY,other_sources_complete=True,book_created_at_rest_end=True)
        with self.assertRaises(Invalid):self.r.tome(choice,['Guidance|XPHB'],POLICY,other_sources_complete=True,book_created_at_rest_end=True)
        with self.assertRaises(Unknown):self.r.tome(choice,[],POLICY,other_sources_complete=False,book_created_at_rest_end=True)
        with self.assertRaises(Unknown):self.r.tome(choice,[],POLICY,other_sources_complete=True,book_created_at_rest_end=False)

    def test_arcanum_not_long_rest_or_character_level(self):
        id='XPHB.warlock.arcanum';ledger=self.ledger(id)
        for e in [self.rest(),self.level('Wizard',2),{'id':'c13','actor':'pc','kind':'character-level-gained','before':12,'after':13}]:
            with self.assertRaises(Invalid):ledger.claim(id,id,e,1)
        ledger.claim(id,id,self.level('Warlock',12),1)

    def test_ritual_caster_acquisition_and_recovery_are_distinct(self):
        r=self.r.rules['XPHB.feat.ritual-caster']
        initial=['Detect Magic|XPHB','Find Familiar|XPHB','Identify|XPHB','Comprehend Languages|XPHB']
        state=DeclaredRitualCaster(self.r,initial,POLICY,character_level=12,ability_scores={'int':13})
        event={'id':'PB5','reason':'character-level-progression','before_level':12,'after_level':13}
        state.add_at_pb_increase(event,'Unseen Servant|XPHB');self.assertEqual(len(state.choices),5)
        with self.assertRaises(Invalid):state.add_at_pb_increase(event,'Alarm|XPHB')
        with self.assertRaises(Invalid):DeclaredRitualCaster(self.r,initial[:2],POLICY,character_level=12,ability_scores={'int':13})
        with self.assertRaises(Unknown):state.advance_level({'id':'item-pb','reason':'unreviewed-item'},'Alarm|XPHB')
        early=DeclaredRitualCaster(self.r,initial,POLICY,character_level=9,ability_scores={'wis':13})
        for level in [10,11,12]:early.advance_level({'id':'c'+str(level),'reason':'character-level-progression','before_level':level-1,'after_level':level})
        early.add_at_pb_increase(event,'Alarm|XPHB');self.assertEqual(len(early.choices),5)
        with self.assertRaises(Invalid):self.ledger(r['id']).claim(r['id'],r['id'],self.rest(),1)

    def test_bard_scroll_requires_actual_magical_secrets_preparation(self):
        with self.assertRaises(Invalid):self.r.bard_scroll_route('Spirit Guardians|XPHB',POLICY,prepared_via_secrets=[])
        self.assertEqual(self.r.bard_scroll_route('Spirit Guardians|XPHB',POLICY,prepared_via_secrets=['Spirit Guardians|XPHB']),
                         'currently-prepared-through-Magical-Secrets')
        self.assertEqual(self.r.bard_scroll_route('Healing Word|XPHB',POLICY,prepared_via_secrets=[]),'ordinary-Bard-list')
        with self.assertRaises(Unknown):self.r.bard_scroll_route('Spirit Guardians|XPHB',POLICY,prepared_via_secrets=[],other_sources=['unbound-Lorehold-background'])

    def test_scroll_copy_cost_and_failure_do_not_grant_a_book_or_preparation(self):
        p=self.r.scroll_copy_plan('Fireball|XPHB',5,POLICY,source_scroll_present=True)
        self.assertEqual((p['hours'],p['gold_gp'],p['dc']),(6,150,13))
        self.assertTrue(p['scroll_destroyed_on_failure']);self.assertFalse(p['actual_payment_or_check_performed'])
        with self.assertRaises(Invalid):self.r.scroll_copy_plan('Fireball|XPHB',3,POLICY,source_scroll_present=True)
        with self.assertRaises(Unknown):self.r.scroll_copy_plan('Fireball|XPHB',5,POLICY,source_scroll_present=False)

    def test_always_prepared_does_not_delete_book_learning(self):
        for id in ['XPHB.wizard.mastery','XPHB.wizard.signature']:
            stage=self.r.rules[id]['stage_relationship']
            self.assertTrue(stage['requires_preexisting_book_spells'])
            self.assertTrue(stage['spell_choice_and_prepared_grant_same_event'])
            self.assertFalse(stage['adds_new_book_entries'])
        with self.assertRaises(Invalid):self.ledger('XPHB.wizard.signature').claim('XPHB.wizard.signature','XPHB.wizard.signature',self.rest(),1)

    def test_origin_joint_package_and_fixed_species(self):
        rows=[r for r in self.r.records.values() if r.get('path')=='5etools-src/data/backgrounds.json']
        sage=next(r['object'] for r in rows if r['object']['name']=='Sage' and r['object']['source']=='XPHB')
        origin_package(sage,{'int':2,'con':1},'Magic Initiate; Wizard|XPHB',species='fixed',fixed_species='fixed')
        for boosts,feat,species in [({'cha':2,'con':1},'Magic Initiate; Wizard|XPHB','fixed'),({'int':2,'con':1},'Magic Initiate; Cleric|XPHB','fixed'),({'int':2,'con':1},'Magic Initiate; Wizard|XPHB','other')]:
            with self.assertRaises(Invalid):origin_package(sage,boosts,feat,species=species,fixed_species='fixed')
        with self.assertRaises(Invalid):origin_package(sage,{'int':2,'con':1},'Magic Initiate; Wizard|XPHB',species='fixed',fixed_species='fixed',base_scores={'int':19,'con':10})

    def test_older_background_existing_feat_is_not_a_second_origin_slot(self):
        rows=[r for r in self.r.records.values() if r.get('path')=='5etools-src/data/backgrounds.json']
        lore=next(r['object'] for r in rows if r['object']['name']=='Lorehold Student')
        sage=next(r['object'] for r in rows if r['object']['name']=='Sage' and r['object']['source']=='PHB')
        legacy_origin(lore,extra_origin_claimed=False,old_species_boost_claimed=False)
        legacy_origin(sage,extra_origin_claimed=True,old_species_boost_claimed=False)
        with self.assertRaises(Invalid):legacy_origin(lore,extra_origin_claimed=True,old_species_boost_claimed=False)
        with self.assertRaises(Invalid):legacy_origin(sage,extra_origin_claimed=True,old_species_boost_claimed=True)

    def test_explicit_books_date_and_unknown_not_zero(self):
        with self.assertRaises(Invalid):self.r.spell('Shield|XPHB',{'allowed_books':[],'sample_date':'2026-12-10'})
        for sample in ['2023-01-01','2024-09-03']:
            with self.assertRaises(Unknown):self.r.spell('Shield|XPHB',{'allowed_books':['XPHB'],'sample_date':sample})
        with self.assertRaises(Unknown):self.r.spell('Shield|XPHB',{})
        with self.assertRaises(Unknown):self.r.model('Unknown Published Caster',10)
        with self.assertRaises(Invalid):self.r.model('Bard',21)
        with self.assertRaises(ValueError):self.r.reader.read_file('../outside.json')
        with self.assertRaises(ValueError):self.r.reader.read_file('homebrews/unread.json')

    def test_canonical_identity_controls_history_and_tome_counts(self):
        variants=['Healing Word|XPHB','healing word|XPHB','HEALING WORD|XPHB','Healing Word|xphb']
        with self.assertRaises(Invalid):
            self.r.history('Bard',[{'id':'B1','level':1,'add':variants}],POLICY,closed_sources=True)
        with self.assertRaises(Invalid):
            self.r.tome(['Guidance|XPHB','guidance|XPHB','GUIDANCE|xphb','Detect Magic|XPHB','Find Familiar|XPHB'],[],
                        POLICY,other_sources_complete=True,book_created_at_rest_end=True)
        choices=['Guidance|XPHB','Mage Hand|XPHB','True Strike|XPHB','Detect Magic|XPHB','Find Familiar|XPHB']
        with self.assertRaises(Invalid):
            self.r.tome(choices,['guidance|xphb'],POLICY,other_sources_complete=True,book_created_at_rest_end=True)
        with self.assertRaises(Unknown):
            self.r.tome(choices,['Unreviewed Other Spell|Unknown'],POLICY,other_sources_complete=True,book_created_at_rest_end=True)

    def test_canonical_identity_preserves_owned_replacement_and_scroll_routes(self):
        h=self.simple_history('Bard',2);old=h[0]['add'][0]
        occupied={s.casefold() for event in h for s in event['add']}
        incoming=next(s['name']+'|'+s['source'] for s in self.r.spells.values()
                      if s['level']==1 and self.r.on_list(s,'Bard') and (s['name']+'|'+s['source']).casefold() not in occupied)
        h[-1]['replace']=[{'old':old.swapcase(),'new':incoming.swapcase()}]
        out=self.r.history('Bard',h,POLICY,closed_sources=True)
        self.assertNotIn(old,out['choices']);self.assertIn(incoming,out['choices'])
        self.assertEqual(self.r.bard_scroll_route('spirit guardians|xphb',POLICY,
            prepared_via_secrets=['SPIRIT GUARDIANS|XPHB']),'currently-prepared-through-Magical-Secrets')

    def test_ritual_caster_canonical_choices_and_atomic_level_bounds(self):
        bad=['Detect Magic|XPHB','detect magic|XPHB','DETECT MAGIC|xphb','Identify|XPHB']
        with self.assertRaises(Invalid):DeclaredRitualCaster(self.r,bad,POLICY,character_level=12,ability_scores={'int':13})
        initial=['Detect Magic|XPHB','Find Familiar|XPHB','Identify|XPHB','Comprehend Languages|XPHB']
        for level in [12.0,True,21]:
            with self.assertRaises(Invalid):DeclaredRitualCaster(self.r,initial,POLICY,character_level=level,ability_scores={'int':13})
        s=DeclaredRitualCaster(self.r,initial,POLICY,character_level=12,ability_scores={'int':13})
        e={'id':'c13','reason':'character-level-progression','before_level':12,'after_level':13}
        before=(s.pb,s.level,set(s.choices),set(s.seen))
        with self.assertRaises(Invalid):s.advance_level(e,'detect magic|xphb')
        self.assertEqual(before,(s.pb,s.level,s.choices,s.seen))
        s.advance_level(e,'alarm|xphb');self.assertIn('Alarm|XPHB',s.choices)
        at20=DeclaredRitualCaster(self.r,initial+['Alarm|XPHB','Unseen Servant|XPHB'],POLICY,
                                 character_level=20,ability_scores={'int':13})
        before=(at20.pb,at20.level,set(at20.choices),set(at20.seen))
        for after in [21,21.0,True]:
            with self.assertRaises(Invalid):at20.advance_level({'id':'c21','reason':'character-level-progression',
                'before_level':20,'after_level':after},"Tenser's Floating Disk|XPHB")
            self.assertEqual(before,(at20.pb,at20.level,at20.choices,at20.seen))

    def test_window_limits_do_not_consume_failed_or_unbound_declarations(self):
        rid='XPHB.wizard.memorize';ledger=self.ledger(rid);event=self.rest('short')
        for level in [21,5.0,True,-1]:
            with self.assertRaises(Invalid):ledger.claim(rid,rid,event,1,class_level=level)
            self.assertEqual(ledger.used,set())
        ledger.claim(rid,rid,event,1,class_level=5)
        rid='XPHB.feat.magic-initiate';ledger=self.ledger(rid)
        for after in [21,5.0,True]:
            e={'id':'invalid','actor':'pc','kind':'character-level-gained','before':20 if after==21 else 4,'after':after}
            with self.assertRaises(Invalid):ledger.claim(rid,rid,e,1)
            self.assertEqual(ledger.used,set())
        legacy='TCE.bard.bardic-versatility';ledger=self.ledger(legacy)
        with self.assertRaises(Unknown):ledger.claim(legacy,legacy,{'id':'fighter4','actor':'pc',
            'kind':'class-level-granting-ASI','class':'Fighter','before':3,'after':4},1,class_level=4)
        self.assertEqual(ledger.used,set())
        tome='XPHB.invocation.pact-of-the-tome'
        # Association with Warlock is not an extra acquisition prerequisite.
        for level in [None,0]:self.ledger(tome).claim(tome,tome,self.rest(),5,class_level=level)

    def test_class_list_lookup_uses_the_registered_printing(self):
        sp=self.r.spell('Cure Wounds|XPHB',POLICY)
        self.assertTrue(self.r.on_list(sp,'Artificer',class_source='EFA'))
        self.assertTrue(self.r.on_list(sp,'Artificer'))
        with self.assertRaises(Unknown):self.r.on_list(sp,'Artificer',class_source='XPHB')
        with self.assertRaises(Unknown):self.r.on_list(sp,'Warlock',class_source='WoW')
        with self.assertRaises(Unknown):self.r.on_list(sp,'Unreviewed Caster')

    def test_unimplemented_daily_history_is_unknown_not_illegal(self):
        for name in ['Cleric','Druid','Paladin','Ranger','Wizard','Artificer']:
            policy={**POLICY,'allowed_books':['XPHB','EFA']}
            with self.assertRaises(Unknown):self.r.history(name,[{'id':'L1','level':1,'add':[]}],policy,closed_sources=True)
        with self.assertRaises(Unknown):self.r.history('Bard',[{'id':'L1','level':1,'add':[]}],POLICY,
                                                     track='unbound-other-track',closed_sources=True)


if __name__=='__main__':unittest.main()
