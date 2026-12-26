"""Declarative stage-inventory auditor, not an Actor/payment authority.

Receipts here are records to validate, never capabilities which authorize game
execution. A scene must independently bind custody, distance, rest, actions and
item effects before any score can use this audit.
"""
from copy import deepcopy
import math
from .item_rules import Invalid, Gap, attunement_limit, eligible_plan, audit_plan_growth

class InventoryAudit:
    execution_bound=False
    def __init__(self,catalog,actors,*,allowed_item_sources,module=None,species_fingerprint,expiry_plan_policy="current-generation-plan",dawn_events=None,wildcard_item_sources=None):
        self.catalog=deepcopy(catalog);self.actors=deepcopy(actors);self.books=set(allowed_item_sources);self.wildcard_books=set(allowed_item_sources if wildcard_item_sources is None else wildcard_item_sources)
        self.module=module;self.species_fingerprint=species_fingerprint
        if expiry_plan_policy not in ['current-generation-plan','original-created-plan']:raise Invalid('unknown explicit plan-lineage interpretation')
        self.expiry_plan_policy=expiry_plan_policy;self.dawn_events=deepcopy(dawn_events or {});self.external_creators={};self._creation_window=None;self._resolving_dawn=None
        if any(type(v) is not int or v<0 for v in self.dawn_events.values()) or len(set(self.dawn_events.values()))!=len(self.dawn_events):raise Invalid('dawn schedule must contain distinct actual clock instants')
        self.items={};self.events=[];self.external_awards={};self.receipts=set();self.rests={};self.now=0;self.stage=None;self.serial=0
        for actor,a in self.actors.items():
            a.setdefault('position',None);a.setdefault('held_tools',None);a.setdefault('attuned',[]);a.setdefault('dead',False)
            a.setdefault('activities',[]);a.setdefault('slot_pools',{});a.setdefault('last_long_rest',None);a.setdefault('transmute_used',False);a.setdefault('drain_used',False)
            if a.get('artificer_level',0):
                if a.get('class_source')!='EFA':raise Gap('actual EFA class printing must be explicit')
                if 'plan_history' not in a:raise Gap('actual plan-growth witness missing: '+actor)
                checked=audit_plan_growth(self.catalog,a['plan_history'],self.books,expected_level=a['artificer_level'],wildcard_item_sources=self.wildcard_books)
                if a.get('known_plans') is not None and a['known_plans']!=checked['known']:raise Invalid('known plans contradict growth witness')
                a['known_plans']=checked['known']
            else:a['known_plans']=[]
    def active_actor(self,actor):
        a=self.actors[actor]
        if any(at<=self.now and key not in self.receipts for key,at in self.dawn_events.items()):raise Gap('pending actual dawn must resolve before active operations')
        if a.get('hp') is None:raise Gap('current life state must not default to able')
        if a['dead'] or a['hp']<=0 or a.get('incapacitated',False):raise Invalid('known inactive actor cannot perform an active operation')
        return a
    def _rmi_nonaction_actor(self,actor):
        # EFA's Long-Rest creation and creation-instant attunement require no
        # Action/Bonus Action/Reaction. Generic Incapacitated is not a ban on
        # these choices, but it is not evidence that an actor is conscious.
        a=self.actors[actor]
        if any(at<=self.now and key not in self.receipts for key,at in self.dawn_events.items()):raise Gap('pending actual dawn must resolve before RMI choices')
        if a.get('hp') is None:raise Gap('current life state must not default to able')
        if a['dead'] or a['hp']<=0 or a.get('unconscious') is True or a.get('conscious') is False:raise Invalid('dead, zero-HP or known unconscious actor cannot make RMI choices')
        if a.get('incapacitated',False) and not (a.get('unconscious') is False or a.get('conscious') is True):raise Gap('generic Incapacitated needs explicit conscious state for this non-action choice')
        return a
    def materializable(self,key):
        d=self.definition(key)
        if d['category']=='variant':raise Gap('concrete base-item printing and availability must be bound for a generic variant')
        if key.startswith('Spellwrought Tattoo'):raise Gap('spell-parameter plan/activation interpretation must be declared before materializing this item')
        return d
    def register_external_creator(self,creator,source_ref):
        if creator in self.actors or creator in self.external_creators or not source_ref:raise Invalid('external creator source missing or duplicate')
        self.external_creators[creator]={'source_ref':source_ref,'dead':False,'death_at':None}
    def event(self,kind,**detail):self.events.append(dict(at=self.now,stage=self.stage,kind=kind,**deepcopy(detail)))
    def advance(self,to):
        if type(to) is not int or to<self.now:raise Invalid('clock cannot go backwards')
        if any(at<to and key not in self.receipts and key!=self._resolving_dawn for key,at in self.dawn_events.items()):raise Gap('a scheduled dawn was skipped; settle its actual event first')
        due=sorted((item['death_expiry'],item['creation_order'],item['id']) for item in self.items.values()
                   if item['active'] and item.get('death_expiry') is not None and item['death_expiry']<=to)
        for at,_,item_id in due:
            self.now=at;self._vanish(item_id,'creator-death-expiry')
        self.now=to
    def stage_to(self,stage,*,at,species_fingerprint):
        if species_fingerprint!=self.species_fingerprint:raise Invalid('species changed')
        self.advance(at);self.stage=stage;self.event('stage-change')
    def definition(self,key):
        q=self.catalog['reviewed_items'].get(key)
        if not q:raise Gap('unreviewed item definition: '+key)
        if q['source'] not in self.books:raise Invalid('item print is outside allowed books')
        return q
    def locate(self,item_id):
        q=self.items[item_id];seen=set()
        while q.get('container'):
            if q['id'] in seen:raise Invalid('container cycle')
            seen.add(q['id']);q=self.items[q['container']]
        position=self.actors[q['holder']]['position'] if q.get('holder') else q['location']
        if position is None:raise Gap('actual location unknown')
        return position
    def _new_item(self,item_id,definition,origin,*,creator=None,plan=None,holder=None,location=None,award_id=None,source_ref=None,creation_origin=None,first_party_acquisition_id=None):
        if item_id in self.items:raise Invalid('item identity reused; stage transitions cannot clone or refill items')
        d=self.materializable(definition)
        if not source_ref:raise Invalid('acquisition source reference missing')
        if (holder is None)==(location is None):raise Invalid('exactly one actual holder or world location required')
        if holder is not None and holder not in self.actors:raise Invalid('unknown holder')
        if origin in ['module-loot','dm-award','external-npc-gift']:
            if not award_id or award_id in self.external_awards or not source_ref:raise Invalid('external award needs a unique source-backed acquisition')
            if origin=='module-loot' and not self.module:raise Invalid('no module context')
            self.external_awards[award_id]=dict(item_id=item_id,rarity=d['rarity'],stage=self.stage,source_ref=source_ref)
        elif origin not in ['class-rmi','ordinary-craft','background-grant','feat-grant','purchase']:raise Invalid('unclassified acquisition channel')
        self.serial+=1
        definition_source=self.catalog['sources']['records'][definition]
        item=dict(definition_source=deepcopy(definition_source),original_definition=definition,original_definition_source=deepcopy(definition_source),original_source_scope='creation' if origin in ['class-rmi','ordinary-craft'] else 'first-registered-state',id=item_id,definition=definition,origin=origin,acquisition_channel=origin,creation_origin=creation_origin or origin,creator=creator,first_party_acquisition_id=first_party_acquisition_id,created_plan=plan,current_plan=plan,holder=holder,location=location,
                  container=None,contents=[],active=True,held=False,worn=False,generation=0,creation_order=self.serial,created_at=self.now,
                  charges=d['charges'],attuned_to=None,attunement_known=True,death_expiry=None,award_id=award_id,source_ref=source_ref)
        self.items[item_id]=item;self.event('item-acquired',item_id=item_id,origin=origin);return item
    def acquire(self,item_id,definition,origin,*,acquisition_receipt_id,source_ref,holder=None,location=None,award_id=None,craft_audit=None,creation_origin=None,creator=None,rmi_plan=None,instance_state=None):
        if origin=='class-rmi':raise Invalid('RMI must use its own actual Long Rest creation window')
        if origin=='purchase':raise Gap('actual market stock/terms/payment adapter is not bound; a value table is not a shop')
        if origin in ['background-grant','feat-grant']:raise Gap('selected build-grant item creation is not bound by this magic-item audit')
        if self.module is not None and origin in ['dm-award','external-npc-gift'] and source_ref not in self.module.get('extra_award_refs',[]):raise Gap('module-first: generic supplemental awards need an explicit scenario variant')
        if not acquisition_receipt_id or acquisition_receipt_id in self.receipts:raise Invalid('acquisition receipt missing or reused')
        if origin=='ordinary-craft':
            if not isinstance(craft_audit,CraftAudit) or not craft_audit.complete or craft_audit.definition!=definition or craft_audit.owner is not self or craft_audit.claimed:raise Gap('completed, unclaimed crafting audit on this same inventory required')
            creator=craft_audit.actor_id;creation_origin='ordinary-craft'
        if creation_origin=='class-rmi' and (creator not in self.external_creators or rmi_plan!=definition or not eligible_plan(self.catalog,definition,20,self.books,wildcard_item_sources=self.wildcard_books)):raise Invalid('external NPC RMI provenance must remain explicit')
        if origin=='module-loot':
            if not isinstance(self.module,dict):raise Invalid('source module loot registry required')
            allowed=self.module.get('loot',{}).get(item_id)
            if not allowed or allowed['definition']!=definition or allowed['source_ref']!=source_ref:raise Invalid('not the actual module object/print')
            stages=self.module['stages']
            if self.stage not in stages or stages.index(self.stage)<stages.index(allowed['available_stage']):raise Invalid('future-stage loot cannot be used early')
        d=self.definition(definition)
        if origin!='ordinary-craft' and d['charges'] is not None and (not isinstance(instance_state,dict) or 'charges' not in instance_state):raise Gap('actual acquired charge state is required; do not refill on acquisition')
        if instance_state is not None and 'death_expiry' in instance_state:
            due=instance_state['death_expiry']
            if creation_origin!='class-rmi' or type(due) is not int or due<=self.now:raise Invalid('invalid or expired inherited RMI lifetime')
        if instance_state is not None and instance_state.get('created_at') is not None:
            if type(instance_state['created_at']) is not int or instance_state['created_at']>self.now:raise Invalid('an existing item cannot be born in the future')
        if instance_state is not None and 'charges' in instance_state:
            value=instance_state['charges']
            if d['charges'] is None or type(value) is not int or not 0<=value<=d['charges']:raise Invalid('invalid acquired charge state')
        if creation_origin=='class-rmi' and (self.external_creators[creator]['dead'] or 'death_expiry' in (instance_state or {})):
            state=instance_state or {};due=state.get('death_expiry');roll=state.get('death_roll')
            if self.external_creators[creator]['death_at'] is None or type(roll) is not int or not 1<=roll<=4 or due!=self.external_creators[creator]['death_at']+roll*86400:raise Gap('inherit the original death timer; never reroll from acquisition')
            if due<=self.now:raise Invalid('already vanished NPC-created item cannot be acquired')
        q=self._new_item(item_id,definition,origin,holder=holder,location=location,award_id=award_id,source_ref=source_ref,creation_origin=creation_origin,creator=creator,plan=rmi_plan,first_party_acquisition_id=acquisition_receipt_id)
        q['party_acquired_at']=self.now
        if origin!='ordinary-craft' and d['attunement']:
            q['attunement_known']=isinstance(instance_state,dict) and 'attuned_to' in instance_state
            if q['attunement_known']:
                previous=instance_state['attuned_to']
                if previous in self.actors:raise Gap('importing an already-attuned party checkpoint needs a native attunement history, not a fresh grant')
                q['attuned_to']=previous
        if origin!='ordinary-craft':q['created_at']=(instance_state or {}).get('created_at')
        if instance_state:
            for key in ['charges','death_expiry','created_at']:
                if key in instance_state:q[key]=instance_state[key]
        if origin=='ordinary-craft':craft_audit.claimed=True
        self.receipts.add(acquisition_receipt_id);return deepcopy(q)

    def live(self,item_id):
        q=self.items.get(item_id)
        if not q or not q['active']:raise Invalid('item is absent or consumed')
        return q
    def transfer(self,item_id,to,*,from_holder,co_located):
        q=self.live(item_id)
        self.active_actor(from_holder)
        if q.get('holder')!=from_holder or q.get('container') or not co_located:raise Invalid('remote or wrong-custodian handoff')
        if self.actors[from_holder]['position'] is None or self.actors[to]['position'] is None or self.actors[from_holder]['position']!=self.actors[to]['position']:raise Invalid('different actual locations')
        q['holder']=to;q['held']=False;q['worn']=False
        self.event('custody-transfer',item_id=item_id,from_holder=from_holder,to=to)
    def hold(self,actor,item_id,*,free_hands):
        self.active_actor(actor);q=self.live(item_id)
        if q['holder']!=actor or q['container'] is not None or free_hands<1:raise Invalid('not actually retrieved/held or no hand')
        q['held']=True;self.event('held',item_id=item_id,actor=actor)
    def put_in(self,item_id,container_id,*,weight_lb,volume_ft3,co_located):
        q=self.live(item_id);c=self.live(container_id)
        if not co_located:raise Invalid('actual touch/containment proximity missing')
        if q is c or q['holder']!=c['holder'] or q['container'] is not None or self.locate(item_id)!=self.locate(container_id):raise Invalid('invalid or remote containment custody')
        if q['definition']=='Bag of Holding|XDMG':raise Gap('extradimensional nesting destruction/Astral gate is not a harmless containment operation')
        if c['definition']!='Bag of Holding|XDMG':raise Gap('container capacity and destruction binding needed')
        if weight_lb is None or volume_ft3 is None:raise Gap('mass/volume cannot be filled with zero')
        if weight_lb<0 or volume_ft3<0:raise Invalid('negative load')
        load=[self.items[i] for i in c['contents']]
        if weight_lb+sum(x['stored_weight_lb'] for x in load)>500 or volume_ft3+sum(x['stored_volume_ft3'] for x in load)>64:
            raise Invalid('Bag of Holding capacity exceeded; destructive overload is not a free storage operation')
        q.update(holder=None,container=container_id,held=False,worn=False,stored_weight_lb=weight_lb,stored_volume_ft3=volume_ft3);c['contents'].append(item_id)
        self.event('contained',item_id=item_id,container_id=container_id)
    def receipt(self,actor,channel,receipt):
        if not isinstance(receipt,dict) or receipt.get('actor')!=actor or receipt.get('channel')!=channel or receipt.get('at')!=self.now or not receipt.get('id'):
            raise Invalid('wrong declared actor/channel/time receipt')
        if not isinstance(receipt['id'],str):raise Invalid('receipt identity must be a string')
        if receipt['id'] in self.receipts:raise Invalid('one receipt cannot pay twice')
        self.receipts.add(receipt['id'])
    def retrieve(self,actor,item_id,receipt):
        self.active_actor(actor);q=self.live(item_id);c=self.live(q.get('container'))
        if c['holder']!=actor:raise Invalid('container is not physically carried')
        self.receipt(actor,'utilize',receipt);c['contents'].remove(item_id);q.update(container=None,holder=actor,held=False)
        self.event('retrieved',item_id=item_id,actor=actor)
    def complete_long_rest(self,actor,rest_id,*,start,finish,slept_hours,light_hours,interruptions=0,started_hp=None,start_state_ref=None,creations=()):
        a=self.actors[actor]
        if type(start) is not int or type(finish) is not int or finish<=start or type(interruptions) is not int or interruptions<0:raise Invalid('invalid rest interval/interruption count')
        if any(type(v) not in [int,float] or not math.isfinite(v) or v<0 for v in [slept_hours,light_hours]):raise Invalid('rest activity durations must be finite and nonnegative')
        if interruptions:raise Gap('interrupted Long Rest/resumption must be qualified by the native rest authority; not executed here')
        if slept_hours<6 or light_hours>2 or finish-start<28800 or abs((slept_hours+light_hours)*3600-(finish-start))>1e-6:raise Invalid('declared sleep/light activity does not match this uninterrupted rest interval')
        if start==self.now:
            current=a.get('hp')
            if current is None:raise Gap('current start HP is unknown')
            if started_hp is None:started_hp=current
            elif started_hp!=current:raise Invalid('claimed starting HP contradicts the current ledger')
            start_state_ref=start_state_ref or 'audit-current-state'
        elif started_hp is None or not isinstance(start_state_ref,str) or not start_state_ref:raise Gap('non-current rest start requires an explicit start-state record')
        if type(started_hp) is not int or started_hp<1:raise Invalid('cannot start Long Rest at zero/unknown HP')
        known_casts=sum(x.get('kind')=='spellcasting-level1plus' and start<=x['start']<finish for x in a['activities'])
        if known_casts:raise Invalid('known non-cantrip casting interrupted this rest')
        if rest_id in self.rests or a['dead']:raise Invalid('invalid Long Rest completion')
        if a['last_long_rest'] is not None and start<a['last_long_rest']+57600:raise Invalid('must wait 16 hours after completion before starting another Long Rest')
        if any(start<x['end'] and finish>x['start'] and x['kind']=='craft' for x in a['activities']):raise Gap('ordinary crafting/rest overlap needs a separate compatible-activity binding')
        self.advance(finish);a['activities'].append({'kind':'long-rest','start':start,'end':finish});a.update(last_long_rest=finish,transmute_used=False,drain_used=False)
        for pool in a['slot_pools'].values():
            if pool.get('expires_at_long_rest'):pool['available']=0;pool['expired']=True
            elif pool['available']<pool['maximum']:pool['recovery_pending']=True
        self.rests[rest_id]=dict(actor=actor,start=start,finish=finish,started_hp=started_hp,start_state_ref=start_state_ref,created=[],plans=[],closed=False,level_at_finish=a['artificer_level'],known_at_finish=list(a['known_plans']))
        self.event('long-rest-finished',actor=actor,rest_id=rest_id);self._creation_window=rest_id
        for creation in creations:
            q=self.create_rmi(actor,rest_id,creation['id'],creation['plan'])
            if creation.get('attune'):
                self.attune(actor,q['id'],instant_creation=True,prerequisites_verified=creation.get('prerequisites_verified',False))
        self.rests[rest_id]['closed']=True;self._creation_window=None
    def create_rmi(self,actor,rest_id,item_id,plan):
        a=self._rmi_nonaction_actor(actor);rest=self.rests.get(rest_id);level=a['artificer_level'];cap=self.catalog['artificer_counts'][str(level)]['active']
        if not rest or rest['actor']!=actor or rest['finish']!=self.now or rest['closed'] or self._creation_window!=rest_id or rest['level_at_finish']!=level:raise Invalid('RMI creation is at the actual Long Rest finish')
        if a['held_tools'] is None:raise Gap('current in-hand tools must be explicitly recorded')
        if "Tinker's Tools|XPHB" not in a['held_tools']:raise Invalid('Tinker tools must be in hand, not merely owned')
        if plan not in rest['known_at_finish'] or not eligible_plan(self.catalog,plan,level,self.books,wildcard_item_sources=self.wildcard_books):raise Invalid('unknown/unqualified plan')
        if len(rest['created'])>=cap or plan in rest['plans']:raise Invalid('creation count/different-plan limit for this rest')
        active=sorted([q for q in self.items.values() if q['active'] and q['creation_origin']=='class-rmi' and q['creator']==actor],key=lambda q:q['creation_order'])
        evict=active[0] if len(active)>=cap else None
        retained=[q for q in active if q is not evict]
        if any(q['current_plan']==plan for q in retained):raise Gap('outside the selected one-active-per-plan interpretation')
        if item_id in self.items:raise Invalid('item identity reused')
        if self.definition(plan)['category']=='variant' or plan.startswith('Spellwrought Tattoo'):raise Gap('concrete parameterized-item binding missing')
        if evict:self._vanish(evict['id'],'oldest-capacity')
        q=self._new_item(item_id,plan,'class-rmi',creator=actor,plan=plan,holder=actor,source_ref='artificer_replicate',first_party_acquisition_id='rmi:'+actor+':'+rest_id+':'+item_id)
        rest['created'].append(item_id);rest['plans'].append(plan);return q
    def attune(self,actor,item_id,*,instant_creation=False,rest_seconds=0,interrupted=False,physical_contact=False,identified_same_rest=False,prerequisites_verified=False):
        if instant_creation:a=self._rmi_nonaction_actor(actor)
        else:
            a=self.actors[actor]
            if a.get('hp') is None:raise Gap('current life state must not default to able')
            if a['dead'] or a.get('hp',0)<=0 or a.get('unconscious') is True or a.get('conscious') is False:raise Invalid('known inactive actor cannot perform ordinary attunement')
            if a.get('incapacitated',False):raise Gap('ordinary attunement needs sustained focus/contact/Short Rest evidence; generic Incapacitated is not itself a rules prohibition')
            a=self.active_actor(actor)
        q=self.live(item_id);d=self.definition(q['definition'])
        if not d['attunement']:raise Invalid('this item does not require attunement')
        if not prerequisites_verified:raise Gap('actual class/spellcaster/item prerequisites need source witness')
        if isinstance(d['attunement'],str):
            if d['attunement']=='by a spellcaster':
                if a.get('artificer_level',0)<1 and not a.get('spellcasting_feature_refs'):raise Invalid('item-only casting is not the spellcaster prerequisite')
            else:raise Gap('item-specific prerequisite has no reviewed binding')
        if q['attuned_to']==actor:return
        if len(a['attuned'])>=attunement_limit(a.get('artificer_level',0)):raise Invalid('attunement capacity exceeded')
        if any(self.items[i]['definition']==q['definition'] for i in a['attuned']):raise Invalid('duplicate copy attunement')
        if instant_creation:
            if q['creation_origin']!='class-rmi' or q['creator']!=actor or q['generation']!=0 or q['created_at']!=self.now or not self._creation_window or item_id not in self.rests[self._creation_window]['created']:raise Invalid('instant attunement only to creator at creation')
        elif rest_seconds<3600 or interrupted or not physical_contact or identified_same_rest:raise Invalid('normal attunement needs its own uninterrupted physical-contact Short Rest')
        if q['attuned_to'] in self.actors:self.actors[q['attuned_to']]['attuned'].remove(item_id)
        q['attuned_to']=actor;q['attunement_known']=True;a['attuned'].append(item_id);self.event('attuned',actor=actor,item_id=item_id)
    def spend_charges(self,actor,item_id,amount,receipt,*,last_charge_d20=None):
        self.active_actor(actor);q=self.live(item_id);d=self.definition(q['definition'])
        if q['definition']!='Wand of Magic Missiles|XDMG':raise Gap('this activation is not bound; rings must not inherit held + Magic from the wand')
        if not q['held'] or q['holder']!=actor or q['container']:raise Invalid('item not held by the user')
        if d['attunement'] and q['attuned_to']!=actor:raise Invalid('holder is not attuned')
        if type(amount) is not int or amount<1 or q['charges'] is None or amount>q['charges']:raise Invalid('unavailable charges')
        if q['definition']=='Wand of Magic Missiles|XDMG' and amount>3:raise Invalid('XDMG wand spends at most three charges per casting')
        if q['definition']=='Wand of Magic Missiles|XDMG' and amount==q['charges'] and (type(last_charge_d20) is not int or not 1<=last_charge_d20<=20):raise Invalid('last charge requires actual d20 destruction result')
        self.receipt(actor,'magic',receipt);q['charges']-=amount;self.event('charges-spent',actor=actor,item_id=item_id,amount=amount);self.actors[actor]['activities'].append({'kind':'spellcasting-level1plus','start':self.now,'end':self.now})
        if q['definition']=='Wand of Magic Missiles|XDMG' and q['charges']==0 and last_charge_d20==1:self._vanish(item_id,'wand-destroyed')
    def consume_healing_potion(self,actor,item_id,receipt,*,recipient,distance):
        self.active_actor(actor);q=self.live(item_id)
        if q['definition']!='Potion of Healing|XDMG':raise Gap('this consumable activation is not bound')
        if q['holder']!=actor or not q['held'] or q['container']:raise Invalid('potion not actually in the administering hand')
        if recipient not in self.actors or self.actors[recipient]['dead'] or not 0<=distance<=5:raise Invalid('recipient/proximity does not match the potion')
        self.receipt(actor,'bonus',receipt);self._vanish(item_id,'potion-consumed')
        self.event('potion-consumption-audited',actor=actor,recipient=recipient,item_id=item_id,healing_effect_executed=False)
    def dawn(self,dawn_id,*,at,rolls):
        if self.dawn_events.get(dawn_id)!=at:raise Gap('not an actual dawn in the declared world schedule')
        if dawn_id in self.receipts:raise Invalid('same dawn cannot recharge twice')
        self._resolving_dawn=dawn_id;self.advance(at)
        for q in self.items.values():
            if not q['active']:continue
            if q['definition']=='Spell-Refueling Ring|EFA':q['used_since_dawn']=False
            elif q['definition'] in ['Wand of Magic Missiles|XDMG','Mind Sharpener|EFA']:
                d=self.definition(q['definition']);r=rolls.get(q['id']);sides=6 if q['definition'].startswith('Wand') else 4
                if type(r) is not int or not 1<=r<=sides:raise Invalid('actual item recharge die missing')
                q['charges']=min(d['charges'],q['charges']+r+(1 if sides==6 else 0))
        self.receipts.add(dawn_id);self._resolving_dawn=None;self.event('dawn',dawn_id=dawn_id)
    def tinker_charge(self,actor,item_id,pool_id,receipt,*,distance):
        a=self.active_actor(actor);q=self.live(item_id);d=self.definition(q['definition']);pool=a['slot_pools'][pool_id]
        if a['artificer_level']<6 or q['creation_origin']!='class-rmi' or q['creator']!=actor or not 0<=distance<=5 or q['charges'] is None:raise Invalid('Charge requires a touched own RMI item that actually uses charges')
        if pool.get('recovery_pending'):raise Gap('normal spell-slot recovery must be reconciled with the native Actor, not assumed empty or full')
        if pool.get('expired') or pool['available']<1 or not 1<=pool['rank']<=9:raise Invalid('unavailable actual spell slot')
        self.receipt(actor,'bonus',receipt);pool['available']-=1;q['charges']=min(d['charges'],q['charges']+pool['rank']);self.event('tinker-charge',actor=actor,item_id=item_id,slot_pool=pool_id)
    def reconcile_slot_recovery(self,actor,pool_id,*,available,source_receipt_id):
        pool=self.actors[actor]['slot_pools'][pool_id]
        if not pool.get('recovery_pending') or pool.get('expires_at_long_rest') or type(available) is not int or not 0<=available<=pool['maximum']:raise Invalid('not a pending normal-pool reconciliation')
        if not isinstance(source_receipt_id,str) or not source_receipt_id or source_receipt_id in self.receipts:raise Invalid('native recovery record missing or reused')
        pool.update(available=available,recovery_pending=False);self.receipts.add(source_receipt_id)
        self.event('native-slot-recovery-recorded',actor=actor,pool=pool_id,source_receipt_id=source_receipt_id)
    def drain(self,actor,item_id,receipt,*,distance):
        a=self.active_actor(actor);q=self.live(item_id);rarity=self.definition(q['definition'])['rarity']
        if a['artificer_level']<6 or a['drain_used'] or q['creation_origin']!='class-rmi' or q['creator']!=actor or not 0<=distance<=5 or rarity not in ['common','uncommon','rare']:raise Invalid('unavailable own-item Drain')
        self.receipt(actor,'bonus',receipt);rank=1 if rarity=='common' else 2;pool='drain:'+receipt['id']
        self._vanish(item_id,'drain');a['drain_used']=True;a['slot_pools'][pool]=dict(rank=rank,available=1,maximum=1,expires_at_long_rest=True,expired=False)
        self.event('drain-slot-created',actor=actor,pool=pool,rank=rank);return pool
    def transmute(self,actor,item_id,new_plan,receipt,*,distance):
        a=self.active_actor(actor);q=self.live(item_id)
        self.materializable(new_plan)
        if a['artificer_level']<6 or a['transmute_used'] or q['creation_origin']!='class-rmi' or q['creator']!=actor or not 0<=distance<=5:raise Invalid('unavailable own-item Transmute')
        if new_plan==q['definition'] or new_plan not in a['known_plans'] or not eligible_plan(self.catalog,new_plan,a['artificer_level'],self.books,wildcard_item_sources=self.wildcard_books):raise Invalid('different known qualified item required')
        if q['contents']:raise Gap('nonempty-container Transmute contents need an explicit effect ruling')
        if any(x['active'] and x['id']!=item_id and x['creator']==actor and x['creation_origin']=='class-rmi' and x['current_plan']==new_plan for x in self.items.values()):raise Gap('outside the selected one-active-per-plan interpretation')
        self.receipt(actor,'magic',receipt)
        if q['attuned_to'] in self.actors:self.actors[q['attuned_to']]['attuned'].remove(item_id)
        previous_definition=q['definition'];previous_source=deepcopy(q['definition_source'])
        current_source=deepcopy(self.catalog['sources']['records'][new_plan])
        q.update(definition=new_plan,definition_source=current_source,current_plan=new_plan,generation=q['generation']+1,charges=self.definition(new_plan)['charges'],attuned_to=None,attunement_known=True,held=False,worn=False,placement_status='requires-actual-hand/wear-state')
        a['transmute_used']=True;self.event('transmuted',actor=actor,item_id=item_id,creation_order=q['creation_order'],generation=q['generation'],from_definition=previous_definition,to_definition=new_plan,from_source=previous_source,to_source=current_source)
    def gain_artificer_level(self,actor,*,learn=(),replace=()):
        a=self.actors[actor]
        if (a.get('hp') is None or a['hp']<=0 or a.get('dead') or a.get('incapacitated')
                or a.get('unconscious') is True or a.get('conscious') is False):
            raise Gap('externally certified level gain in this life state is unbound; this is not a RAW action requirement')
        a=self.active_actor(actor);level=a['artificer_level']+1;row={'artificer_level':level,'learn':list(learn),'replace':list(replace)}
        history=[*a['plan_history'],row];checked=audit_plan_growth(self.catalog,history,self.books,expected_level=level,wildcard_item_sources=self.wildcard_books)
        a.update(known_plans=checked['known'],artificer_level=level,plan_history=history)
        anchor='current_plan' if self.expiry_plan_policy=='current-generation-plan' else 'created_plan'
        for old,new in replace:
            for q in list(self.items.values()):
                if q['active'] and q['creation_origin']=='class-rmi' and q['creator']==actor and q[anchor]==old:self._vanish(q['id'],'plan-replaced')
        self.event('artificer-level-gained',actor=actor,level=level,expiry_plan_policy=self.expiry_plan_policy)
    def creator_died(self,actor,*,delay_rolls):
        state=self.actors.get(actor,self.external_creators.get(actor))
        if state is None:raise Invalid('unknown creator')
        if state['dead']:raise Invalid('creator is already recorded dead; the original death time cannot restart')
        if state.get('death_at') is not None or any(e['kind']=='creator-died' and e.get('actor')==actor for e in self.events):raise Gap('revival and a subsequent death require a separate lifecycle binding; no new grace period is issued')
        if actor in self.actors:
            self.actors[actor].update(dead=True,death_at=self.now)
            for item_id in list(self.actors[actor]['attuned']):self.items[item_id]['attuned_to']=None
            self.actors[actor]['attuned']=[]
        elif actor in self.external_creators:self.external_creators[actor].update(dead=True,death_at=self.now)
        else:raise Invalid('unknown creator')
        for q in self.items.values():
            if q['attuned_to']==actor:q['attuned_to']=None;q['attunement_known']=True
            if q['active'] and q['creation_origin']=='class-rmi' and q['creator']==actor:
                if q['death_expiry'] is not None:raise Gap('a second death while a disappearance timer is pending needs an explicit interpretation')
                roll=delay_rolls.get(q['id'])
                if type(roll) is not int or not 1<=roll<=4:raise Invalid('actual per-item 1d4 disappearance delay required by selected model')
                q['death_expiry']=self.now+roll*86400
        self.event('creator-died',actor=actor)
    def _vanish(self,item_id,reason):
        q=self.live(item_id);location=self.locate(item_id)
        if q['contents'] and reason not in ['oldest-capacity','drain','plan-replaced','creator-death-expiry']:raise Gap('container destruction is not the RMI harmless-vanish exception')
        for child in q['contents']:
            self.items[child].update(container=None,holder=None,location=location,held=False,worn=False)
        q['contents']=[]
        if q['container'] is not None:self.items[q['container']]['contents'].remove(item_id)
        if q['attuned_to'] in self.actors:self.actors[q['attuned_to']]['attuned'].remove(item_id)
        q.update(active=False,held=False,worn=False,attuned_to=None,container=None,holder=None,location=location,physical_disposition='empty potion-container remainder is not bound' if reason=='potion-consumed' else 'ashes' if reason=='wand-destroyed' else 'RMI item vanished')
        self.event('item-retired',item_id=item_id,reason=reason,contents_location=location)
    def snapshot(self):
        return deepcopy(dict(execution_bound=False,allowed_item_sources=sorted(self.books),allowed_wildcard_item_sources=sorted(self.wildcard_books),at=self.now,stage=self.stage,items=self.items,actors=self.actors,external_awards=self.external_awards,
                             species_fingerprint=self.species_fingerprint,pending_dawns=[k for k,v in self.dawn_events.items() if v<=self.now and k not in self.receipts],expiry_plan_policy=self.expiry_plan_policy,dawn_events=self.dawn_events,external_creators=self.external_creators,events=self.events))


class CraftAudit:
    """Budget/work evidence checker; does not itself cast, craft in a Session or shop."""
    def __init__(self,catalog,definition,owner,actor_id,*,tool,base_item_gp,required_spells=(),route="xdmg",spell_level=None,subclass=None):
        from .item_rules import craft_quote
        self.definition=definition;d=catalog['reviewed_items'][definition];self.owner=owner;self.actor_id=actor_id;self.tool=tool;self.claimed=False;actor=self.actor
        required_route='healing-potion' if definition=='Potion of Healing|XDMG' else 'spell-scroll' if definition.startswith('Spell Scroll') else 'xdmg'
        if route!=required_route:raise Invalid('the selected recipe does not create this item definition')
        if subclass is not None and (actor.get('subclass')!=subclass or actor.get('artificer_level',0)<3):raise Invalid('crafting feature is not actually acquired')
        self.quote=craft_quote(catalog,rarity=d['rarity'],category=d['category'],route=route,base_item_gp=base_item_gp,
                               consumable=d['consumable'],spell_level=spell_level,subclass=subclass)
        if self.quote['total_gp'] is None:raise Gap('base component value/availability is not settled')
        if d['category']=='variant':raise Gap('concrete crafted base variant is not bound')
        if definition.startswith('Spell Scroll') or definition.startswith('Spellwrought Tattoo'):raise Gap('spell-specific material payments, granting source and scribe statistics need a separate binding; budget quote is not completion')
        if definition=='Wand of Magic Missiles|XDMG' and 'Magic Missile|XPHB' not in required_spells:raise Invalid('all spells cast by the wand must be prepared during ordinary crafting')
        if definition.startswith('Spell Scroll') and (route!='spell-scroll' or not required_spells):raise Invalid('a scroll recipe needs its actual prepared spell')
        if definition=='Potion of Healing|XDMG' and route!='healing-potion':raise Invalid('use the PHB special healing-potion recipe')
        if route=='xdmg':
            allowed={'wand':{"Woodcarver's Tools|XPHB"},'ring':{"Jeweler's Tools|XPHB"},'potion':{"Alchemist's Supplies|XPHB","Herbalism Kit|XPHB"},'wondrous':{"Tinker's Tools|XPHB"}}
            if d['category'] not in allowed or tool not in allowed[d['category']]:raise Gap('category/base-specific required tool has not been supplied')
        self.required_spells=set(required_spells);self.seconds=0;self.windows=[];self.receipts=set();self.materials_paid=False
        self._check_current_requirements()
    def _check_current_requirements(self):
        actor=self.actor;route=self.quote['route'];tool=self.tool
        if route in ['xdmg','spell-scroll'] and 'skills' not in actor:raise Gap('skill choices are unknown, not absent')
        if route=='xdmg' and 'arcana' not in actor.get('skills',[]):raise Invalid('ordinary magic crafting requires Arcana')
        if route=='healing-potion' and tool!='Herbalism Kit|XPHB':raise Invalid('Healing Potion requires Herbalism Kit')
        if route=='spell-scroll':
            if not actor.get('spellcaster') or not ('arcana' in actor.get('skills',[]) or "Calligrapher's Supplies|XPHB" in actor.get('tool_proficiencies',[])):raise Invalid('scroll scribe prerequisites missing')
        else:
            if 'tool_proficiencies' not in actor:raise Gap('current tool proficiency is unknown')
            if tool not in actor['tool_proficiencies']:raise Invalid('actual crafting tool proficiency missing')
        if route!='spell-scroll':
            if 'tools_available' not in actor:raise Gap('current tool availability is unknown')
            if tool not in actor['tools_available']:raise Invalid('actual crafting tool unavailable')
    @property
    def actor(self):return self.owner.actors[self.actor_id]
    def fund(self,receipt_id,*,materials_available):
        if self.materials_paid or not isinstance(receipt_id,str) or not receipt_id or not materials_available:raise Invalid('materials missing or payment repeated')
        cp=round(self.quote['total_gp']*100)
        if self.actor.get('money_cp',0)<cp:raise Invalid('insufficient actual crafting funds')
        self.actor['money_cp']-=cp;self.materials_paid=True;self.receipts.add(receipt_id)
    def work(self,receipt_id,*,start,end,prepared_spells):
        if not self.materials_paid or not isinstance(receipt_id,str) or not receipt_id or receipt_id in self.receipts or end<=start or end-start>28800:raise Invalid('invalid crafting work record')
        self._check_current_requirements()
        if any(start<b and end>a for a,b in self.windows):raise Invalid('overlapping work cannot be counted twice')
        if not self.required_spells<=set(prepared_spells):raise Invalid('required spells not prepared during this work day')
        if self.actor.get('hp') is None:raise Gap('current maker life state unknown')
        if self.actor.get('dead') or self.actor['hp']<=0:raise Invalid('inactive maker cannot work')
        if start//86400!=(end-1)//86400:raise Invalid('split work receipts at the day boundary')
        day=start//86400;existing=sum(b-a for a,b in self.windows if a//86400==day)
        if existing+end-start>28800:raise Gap('extra daily crafting progress beyond the declared 8-hour workday is unbound')
        if any(start<x['end'] and end>x['start'] for x in self.actor['activities']):raise Gap('conflicting work/rest activity receipt')
        if start<self.owner.now:raise Invalid('work must be replayed at its actual chronological time')
        self.owner.advance(end)
        self.actor['activities'].append({'kind':'craft','start':start,'end':end});self.windows.append((start,end));self.seconds+=end-start;self.receipts.add(receipt_id)
    @property
    def complete(self):return self.materials_paid and self.seconds>=self.quote['work_hours']*3600


def atomic(method):
    def wrapped(self,*args,**kwargs):
        before=deepcopy(self.__dict__)
        try:return method(self,*args,**kwargs)
        except (Invalid,Gap,KeyError,TypeError,ValueError):
            self.__dict__.clear();self.__dict__.update(before);raise
    wrapped.__name__=method.__name__;return wrapped

# Rejected declarative records change none of this auditor's state. This never
# refunds a real Actor payment outside the auditor; invalid native evidence
# instead leaves the prospective execution uncertified.
for _name in ['register_external_creator','advance','stage_to','acquire','transfer','hold','put_in','retrieve','complete_long_rest','create_rmi','attune','spend_charges','dawn','tinker_charge','reconcile_slot_recovery','drain','transmute','gain_artificer_level','creator_died','_vanish','consume_healing_potion']:
    setattr(InventoryAudit,_name,atomic(getattr(InventoryAudit,_name)))
