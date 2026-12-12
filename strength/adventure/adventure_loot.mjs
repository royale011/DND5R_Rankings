// Installed only in the derived loot edition. Policies receive player(id),
// never the trusted host, native Actors, inventory or Session tickets.
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {Actor,Dice} from './native.mjs';
import {openParty} from './party_source.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {registerOwnTurns} from './own-turn-binding.mjs';
import {AdventureSession} from './loot-session.mjs';
import {healAmount} from './loot-healing.mjs';
import {applyDedicatedRest} from './loot-rest.mjs';

const rules=JSON.parse(readFileSync(new URL('./loot-evidence.json',import.meta.url)));
const need=(ok,message)=>{if(!ok)throw new Error(message);};
const ref=k=>rules.refs[k].sourceId;
const copy=structuredClone,DAY=86400,DAWN=21600,WAND='Wand of Magic Missiles|XDMG';
const sameFields=(obj,keys)=>Object.keys(obj).sort().join()===keys.slice().sort().join();
const band=(rows,level)=>rows.find(r=>r.min<=level&&level<=r.max);
const def=k=>{need(Object.hasOwn(rules.defs,k),'unbound item definition');return rules.defs[k];};
const fixture='fixture:bounded-loot-check';
const conscious=a=>a&&!a.dead&&a.hp>0&&!a.incapacitated&&!a.special?.incapacitated;
const scopes={forge:'1E',vault:'1C',tofw:'4C',fallback:null};
const rarities=['common','uncommon','rare','very rare','legendary'];
export const budgetRules=()=>copy({earned:rules.earned.map(e=>({...e,counts:Object.fromEntries(rarities.map(k=>[k,e.counts[k]]))})),
  initial:rules.initial,inputs:rules.inputs});

export function defaultSeats(mode){
  const short=['vault','tofw'].includes(mode);
  return (short?['Wizard3','Rogue3']:['Wizard','Artificer','Rogue']).map(k=>({
    id:k.replace('3',''),playerId:'player:'+k,characterId:'pc:'+k,pick:rules.picks[k]}));
}

/** Choices are approved during private setup. Pure witness callbacks certify
 * actual host milestones, not player declarations. No module uses fallback. */
export function openLootScene({mode='fallback',card=scopes[mode],seed=1,partyId='party:loot-check',seats=defaultSeats(mode),
  initial=[],parcels=[],goldGp=0,legacyWandCharges=null,
  foundryWitness=()=>false,fallbackWitness=()=>false,vaultWitness=()=>false,escortWitness=()=>false}={}){
  need(Object.hasOwn(scopes,mode)&&card===scopes[mode]&&typeof partyId==='string'&&partyId.length,'exact scenario and party identity required');
  if(mode!=='fallback')need(rules.indexScopes.some(s=>s.card===card)&&!parcels.length,'module overrides fallback parcels');
  need(Array.isArray(seats)&&seats.length&&['id','playerId','characterId'].every(k=>
    seats.every(s=>typeof s[k]==='string'&&s[k]&&s[k]!==partyId)&&new Set(seats.map(s=>s[k])).size===seats.length),
    'distinct native actor, player and PC IDs required in this seat model');
  need(seats.every(s=>Object.values(rules.picks).includes(s.pick)),'unreviewed source seat');
  need(Number.isSafeInteger(goldGp)&&goldGp>=0&&(mode==='fallback'||goldGp===0),'only explicitly allocated fallback fixture GP is bound');
  need(legacyWandCharges===null||Number.isInteger(legacyWandCharges)&&legacyWandCharges>=0&&legacyWandCharges<=7,
    'legacy hoard wand history must be explicit or unknown');
  const roster=new Map(copy(seats).map(s=>[s.id,s]));
  const levels=new Set(seats.map(s=>Number(s.pick.split(':')[1])));
  need(levels.size===1,'mixed-level tier adjudication is unbound');
  const [partyLevel]=levels,tier=rules.earned.indexOf(band(rules.earned,partyLevel))+1;
  need(mode!=='tofw'||partyLevel===3,'ToFW grant is a campaign-level-3 creation event');
  need(['fallback','tofw'].includes(mode)||!initial.length,'no generic starting allocation under module overrides');
  const startBudget=mode==='tofw'?{[rules.overrides.tofw.rarity]:rules.overrides.tofw.physicalCount}:band(rules.initial,partyLevel)?.counts??{};
  const opening=copy(initial),earned=new Map(),usedInitial=new Map();
  for(const c of opening){
    need(sameFields(c,['actorId','item'])&&roster.has(c.actorId),'starting choice needs its actual PC seat');
    const d=def(c.item),key=JSON.stringify([roster.get(c.actorId).characterId,d.rarity]);
    const n=(usedInitial.get(key)??0)+1;
    need(d.print===(mode==='fallback'?'XDMG':'DMG')&&n<=(startBudget[d.rarity]??0),'starting choice exceeds its PC rarity allowance or printing');
    usedInitial.set(key,n);
  }
  for(const p of copy(parcels)){
    need(sameFields(p,['id','items','notBefore'])&&typeof p.id==='string'&&p.id&&!earned.has(p.id)&&
      Number.isSafeInteger(p.notBefore)&&p.notBefore>=0&&Array.isArray(p.items)&&p.items.length&&
      p.items.every(k=>def(k).print==='XDMG'),'invalid or duplicate private earned parcel');
    earned.set(p.id,p);
  }
  const usedEarned=new Map(),stockIds=new Map(),log=[],queued=[],events=new Map();
  let session,store,party,people,serial=0,worldSerial=0,nextDawn=DAWN,vaultReceipt=null;
  const clock=()=>session?.now??0,zone=id=>session?.position(id).at??'camp';
  const body=id=>people?.get(id)?.actor,resting=id=>party.rests.state(id).active;
  const able=id=>conscious(body(id))&&!resting(id);
  const dice=new Dice(seed),slotsMax=new Map(),initialPhysical=[];
  // One authored local contact group (within 5 ft) per room; no LOS across rooms.
  const near=(a,b)=>zone(a)===zone(b);
  for(const s of seats){
    if(s.pick.startsWith('Wizard:'))initialPhysical.push(
      {id:'book:'+s.id,kind:'spellbook',owner:s.id,holder:s.id,sourceRef:fixture+':existing-personal-book'},
      {id:'pouch:'+s.id,kind:'component-pouch',holder:s.id,sourceRef:fixture+':ordinary-component-pouch'});
    if(s.pick.startsWith('Artificer:'))initialPhysical.push(
      {id:'tools:'+s.id,uid:"Tinker's Tools|XPHB",kind:'plain',holder:s.id,sourceRef:fixture+':existing-tools'},
      {id:'shield:'+s.id,uid:'Shield|XPHB',kind:'plain',holder:s.id,held:true,shield:true,sourceRef:fixture+':existing-shield'});
  }
  if(goldGp){
    const wizard=seats.find(s=>s.pick.startsWith('Wizard:'));
    need(wizard,'fixture GP needs a real Wizard recipient');
    initialPhysical.push({id:'study-gp',kind:'gold',holder:wizard.id,quantity:goldGp,valueCp:100,sourceRef:fixture+':explicit-study-gp'});
  }
  const inventory=createCastingInventory({actors:seats.map(s=>({id:s.id,hands:2,canSpeak:true,
    wearingArmor:!s.pick.startsWith('Wizard:'),sourceRef:fixture+':native-seat'})),clock,locate:zone,items:initialPhysical,
    withinReach:({actorId,at})=>zone(actorId)===at,accepts:id=>able(id)});
  party=openParty({clock,dice,createInformationState,
    bindInformation:state=>createInformationResolver({state,adapters:{now:clock}}),members:seats.map(s=>({
      id:s.id,pick:s.pick,inventory:inventory.forActor(s.id),lastLongRestFinished:null,
      ...(s.pick.startsWith('Wizard:')?{scribing:{bookId:'book:'+s.id,workZone:'camp',sourceRef:fixture+':dedicated-study'}}:{})}))});
  people=new Map(party.actors.map(m=>[m.id,m]));
  for(const m of people.values()){
    need(m.actor instanceof Actor&&!m.actor.incapacitated,'native party required');
    slotsMax.set(m.id,[...m.actor.slots]);
    let independent=false;
    Object.defineProperty(m.actor,'incapacitated',{enumerable:true,get:()=>independent||resting(m.id)?.activity==='sleep',
      set:x=>{need(typeof x==='boolean','invalid incapacity');independent=x;}});
  }
  function sleepGuard(id,activity){
    need(activity!=='sleep'||inventory.forActor(id).read().held.length===0,'sleep with held objects needs an actual drop provider');
  }
  const rest=party.rests,beginRest=rest.begin.bind(rest),resumeRest=rest.resume.bind(rest),restActivity=rest.activity.bind(rest);
  Object.defineProperties(rest,{
    begin:{value(id,kind,{activity=kind==='long'?'sleep':'light'}={}){sleepGuard(id,activity);return beginRest(id,kind,{activity});}},
    resume:{value(id,{activity='sleep'}={}){sleepGuard(id,activity);return resumeRest(id,{activity});}},
    activity:{value(id,activity){sleepGuard(id,activity);return restActivity(id,activity);}}
  });
  const rmi=party.rmiWorlds[0]??null,turns=registerOwnTurns(party);
  const meta=(id,sourceRef)=>({id,sourceRef,edition:party.edition,testRefs:['tests/adventure_loot.mjs'],propose:()=>[],begin:()=>({ok:true})});
  const note=(kind,detail)=>log.push(copy({kind,at:clock(),...detail}));
  const onTurn=id=>!!session.currentTurn(id);

  // Only provenance indexes IDs. The native inventory owns the same physical
  // instance from discovery/receipt through transfer, use and destruction.
  function admit({pool,origin,items,holder=null,location=null,sourceRef,personal=false,actionId=null}){
    need(!stockIds.has(pool)&&items.length>0,'replayed or empty acquisition');
    const seat=personal?roster.get(holder):null,subject=seat?.characterId??partyId;
    const provenance={pool,origin,subject,chooser:seat?.playerId??null,partyId,admittedAt:clock(),actionId};
    const rows=items.map((key,i)=>{
      const d=def(key);
      return {id:'external-loot:'+(serial+i+1),key,uid:d.uid,sourceRef,definitionRef:rules.refs[key],spellRef:d.spellRef??null,
        kind:d.effect==='copy-only'?'spell-scroll':'plain',quantity:1,holder,zone:location,
        charges:key==='legacy-wand'&&pool==='forge:hoard'?legacyWandCharges:d.charges,attunedTo:null,
        spellUid:d.spellUid??null,scrollLevel:d.scrollLevel??null,owner:holder===null?null:subject,provenance,
        acquired:holder===null?null:{...provenance,at:clock(),holder}};
    });
    store.insertBatch(rows);
    const ids=rows.map(x=>x.id);serial+=ids.length;stockIds.set(pool,ids);
    note(holder===null?'discovered':'acquired',{pool,origin,subject,actionId,sourceRef,items:ids});return copy(ids);
  }
  function local(id){
    return store.items().filter(x=>x.alive&&(x.holder===id||x.holder===null&&x.zone===zone(id))).map(x=>{
      const d=def(x.key),attuned=x.attunedTo===id&&!body(id).dead;
      return {id:x.id,uid:x.uid,spellUid:x.spellUid,holder:x.holder,owner:x.owner,held:x.held,attuned,
        requiresAttunement:!!d.attune,charges:attuned?x.charges:null,
        effectBound:!['copy-only','unbound'].includes(d.effect),copyBound:d.effect==='copy-only'};
    });
  }
  function issueWorld(kind,at,detail={}){
    const ticket='world-loot:'+ ++worldSerial;
    const e={adapterId:'loot:world',sourceRef:fixture,kind,at,ticket,...detail};events.set(ticket,e);return e;
  }
  const world={...meta('loot:world',ref('activation')),precheck(){throw Error('referee event only');},resolve:()=>({ok:false}),
    world(ctx){const e=events.get(ctx.attempt.ticket);return e&&ctx.now===e.at&&e.kind===ctx.attempt.kind?{ok:true,apply:true}:{ok:false,reason:'foreign/replayed loot event'};},
    apply(ctx){
      const e=events.get(ctx.attempt.ticket);events.delete(ctx.attempt.ticket);
      if(e.kind==='dawn'){
        for(const x of store.items()){
          if(!x.alive||x.charges===null||x.charges>=def(x.key).charges)continue;
          const die=def(x.key).effect==='wand'?dice.die(6):null;
          const after=Math.min(def(x.key).charges,x.charges+(die??0)+1);
          store.change(x.id,{charges:after});note('dawn-recharge',{itemId:x.id,before:x.charges,after,die});
        }
        nextDawn+=DAY;queued.push(issueWorld('dawn',nextDawn));return;
      }
      if(e.kind==='vault'){
        if(!able(e.holder)||zone(e.holder)!=='camp'){note('vault-not-received',{holder:e.holder});return;}
        admit({pool:'vault-1c',origin:'module-earned',items:[e.item],holder:e.holder,sourceRef:ref('grant:kftgv-1c-completion'),actionId:ctx.actionId});return;
      }
      if(e.kind==='loss'){
        const x=store.inspect(e.itemId);
        if(x?.alive){store.change(x.id,{endReason:e.reason});note('loss',{itemId:x.id,reason:e.reason,actionId:ctx.actionId});}
        return;
      }
      throw Error('unbound loot world event');
    }};
  const sites=['camp','shrine','den','hoard'];
  const edges=mode==='forge'?sites.slice(1).flatMap(at=>[['camp',at],[at,'camp']]).map(([from,to])=>({
    id:from+'>'+to,from,to,sourceRef:fixture+':local-access-only'})):[];
  const moving=new Set();
  const walk={...meta('loot:walk',fixture),precheck(o,d){
    need(onTurn(o.actorId)&&able(o.actorId)&&edges.some(e=>e.from===zone(o.actorId)&&e.to===d.to)&&sameFields(d,['adapterId','to']),'unbound route');
    return {channel:'movement',duration:6,payment:null,onInterrupt:true};},
    begin:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
    resolve(ctx){const from=zone(ctx.actorId),to=ctx.attempt.to;return {ok:true,apply:true,effects:[{
      kind:'transfer',mode:'movement',edgeId:from+'>'+to,from,to,ids:[ctx.actorId],capacity:1,loads:[{id:ctx.actorId,units:1}]}]};},
    apply(ctx){if(ctx.phase==='begin')moving.add(ctx.actorId);else moving.delete(ctx.actorId);}};
  const noTransit=id=>able(id)&&!moving.has(id);
  const canSearch=id=>mode==='forge'&&noTransit(id)&&sites.slice(1).includes(zone(id));
  const search={...meta('loot:search',ref('lexical:1E:0')),propose:o=>canSearch(o.actorId)?[{}]:[],
    precheck(o,d){need(onTurn(o.actorId)&&sameFields(d,['adapterId'])&&canSearch(o.actorId),'no current local search');return {channel:'main',duration:6,payment:null};},
    resolve(ctx){return canSearch(ctx.actorId)?{ok:true,apply:true}:{ok:false,reason:'no current local search'};},
    apply(ctx){
      const site=zone(ctx.actorId),pool='forge:'+site;
      if(stockIds.has(pool)||foundryWitness({actorId:ctx.actorId,site,now:clock()})!==true)return;
      admit({pool,origin:'module-find',location:site,sourceRef:ref({shrine:'lexical:1E:0',den:'lexical:1E:1',hoard:'nightscale'}[site]),
        items:site==='hoard'?['legacy-wand','legacy-healing']:rules.sites[site],actionId:ctx.actionId});
    }};

  const attunements=new Map();
  const spellcaster=id=>['Wizard','Artificer'].includes(body(id)?.p.cls);
  function canAttune(id,x){
    if(!x?.alive||x.holder!==id||!x.held||!noTransit(id)||!def(x.key).attune||!spellcaster(id))return false;
    const existing=store.items().filter(y=>y.alive&&y.attunedTo===id);
    return existing.length<3&&!existing.some(y=>y.uid===x.uid);
  }
  const pending=new Map();
  // Visible scope/position can govern declarations. The target's private
  // defenses and HP are read only after payment, in the effect handler.
  const visibleTo=(id,t)=>roster.has(t)&&!moving.has(t)&&near(id,t);
  const missileTargets=(id,targets)=>Array.isArray(targets)&&targets.every(t=>visibleTo(id,t)&&body(t).p.cls==='Rogue');
  function missileEffect(ctx,targets,spellRef,itemId){
    const resolved=noTransit(ctx.actorId)?targets.filter(t=>visibleTo(ctx.actorId,t)):[];
    if(resolved.length!==targets.length)note('target-lost',{actionId:ctx.actionId,original:targets,resolved,paymentRetained:true});
    for(const t of resolved){
      const a=body(t);
      need(conscious(a)&&!resting(t)&&!a.p.gear.size&&!a.con&&!a.temp&&!a.prayer&&!(a.barrierPool>0),
        'execution gap: target defense, rest or life state is unbound');
    }
    const hits=resolved.map(target=>({target,face:dice.die(4)})),total=new Map();
    for(const h of hits)total.set(h.target,(total.get(h.target)??0)+h.face+1);
    if([...total].some(([t,n])=>n>=body(t).hp)){
      note('effect-gap',{actionId:ctx.actionId,hits,reason:'damage reaches an unbound zero-HP lifecycle'});
      throw Error('execution gap: lethal damage is outside this local item check');
    }
    const changes=[...total].map(([target,damage])=>{const a=body(target),before=a.hp;a.hit(damage,dice);return {target,before,damage,after:a.hp};});
    note('magic-missile',{actorId:ctx.actorId,itemId,hits,changes,actionId:ctx.actionId,spellRef,slotPayment:itemId===null});
  }
  function activation(id,d){
    if(!noTransit(id))return null;
    const x=store.inspect(d.itemId);
    const darts=max=>sameFields(d,['adapterId','itemId','charges','targets'])&&Number.isInteger(d.charges)&&
      d.charges>=1&&d.charges<=max&&d.targets?.length===d.charges+2&&missileTargets(id,d.targets)&&!body(id).rageOn;
    if(!x){
      const r=inventory.inspect(d.itemId);
      if(r?.alive&&r.rmi&&r.holder===id&&r.held&&r.uid===WAND&&rmi&&darts(3))return {effect:'rmi-wand',channel:'main'};
      return null;
    }
    if(!x.alive||x.holder!==id)return null;
    const info=def(x.key);
    if(info.effect==='healing'&&x.held&&sameFields(d,['adapterId','itemId','target'])&&visibleTo(id,d.target))
      return {effect:'healing',channel:info.print==='DMG'?'main':'bonus',x,info};
    if(info.effect==='pearl'&&x.attunedTo===id&&spellcaster(id)&&sameFields(d,['adapterId','itemId','rank'])&&
      Number.isInteger(d.rank)&&d.rank>=1&&d.rank<=3&&body(id).slots[d.rank-1]<slotsMax.get(id)[d.rank-1])
      return {effect:'pearl',channel:'main',x,info};
    if(info.effect==='wand'&&x.held&&darts(info.print==='DMG'?7:3))return {effect:'wand',channel:'main',x,info};
    return null;
  }
  const activate={...meta('loot:activate',ref('activation')),
    propose(o){
      const id=o.actorId,targets=[...roster.keys()].filter(t=>visibleTo(id,t));
      const heldRmi=people.get(id).rmi?.view().items.filter(x=>x.held&&x.uid===WAND)??[];
      const candidates=[...local(id).filter(x=>x.holder===id),...heldRmi].flatMap(x=>{
        if(x.uid.includes('Potion of Healing|')&&x.held)return targets.map(target=>({itemId:x.id,target}));
        if(x.uid.includes('Wand of Magic Missiles|')&&x.held)return targets.filter(t=>body(t).p.cls==='Rogue')
          .map(t=>({itemId:x.id,charges:1,targets:[t,t,t]}));
        if(x.uid==='Pearl of Power|XDMG'&&x.attuned&&x.charges>0)return [1,2,3].map(rank=>({itemId:x.id,rank}));
        return [];
      });
      return candidates.filter(d=>activation(id,{adapterId:'loot:activate',...d}));
    },
    precheck(o,d){const p=activation(o.actorId,d);need(onTurn(o.actorId)&&p,'no legal current activation');return {channel:p.channel,duration:6,payment:null,onInterrupt:true};},
    begin(ctx){
      const d=ctx.attempt,p=activation(ctx.actorId,d);
      if(!p)return {ok:false,reason:'activation no longer legal'};
      // Payment after reserving the action. Queries cannot probe balances.
      if(p.effect==='rmi-wand'){
        const m=people.get(ctx.actorId),req={actorId:m.id,claim:{rmi:'cast',itemId:d.itemId,charges:d.charges}};
        const snapshot=m.io.snapshot(),q=m.io.enumerate(req,snapshot)[0];
        if(!q)return {ok:false,reason:'the actual item cannot pay this activation'};
        return {ok:true,apply:true,payload:{req,q,snapshotVersion:snapshot.version}};
      }
      if(p.effect==='wand'&&p.x.charges===null)return {ok:false,reason:'execution gap: actual hoard charge history unbound'};
      if((p.effect==='wand'||p.effect==='pearl')&&!(p.x.charges>=(d.charges??1)))return {ok:false,reason:'the actual item cannot pay this activation'};
      return {ok:true,apply:true};
    },
    resolve:()=>({ok:true,apply:true}),interrupt:()=>({ok:true,apply:true}),
    apply(ctx,{payload}){
      const id=ctx.actorId,d=ctx.attempt,a=body(id);
      if(ctx.phase==='begin'){
        const p=activation(id,d);need(p,'activation changed');
        if(p.effect==='wand'){
          const before=p.x.charges,after=before-d.charges,lastDie=after===0?dice.die(20):null;
          store.change(d.itemId,{charges:after,...(lastDie===1?{endReason:'last-charge-destroyed'}:{})});
          note('wand-paid',{itemId:d.itemId,actorId:id,before,after,lastDie,actionId:ctx.actionId,slotPayment:false});
        }else if(p.effect==='rmi-wand'){
          need(people.get(id).io.commit(payload.req,{...payload.q,expectedVersion:payload.snapshotVersion,actionId:ctx.actionId,phase:'start'}),'RMI payment changed');
        }
        pending.set(ctx.actionId,p);return;
      }
      const p=pending.get(ctx.actionId);need(p,'missing actual activation');pending.delete(ctx.actionId);
      const wand=p.effect==='wand'||p.effect==='rmi-wand';
      if(p.effect==='rmi-wand')need(rmi.paid(ctx.actionId)?.actorId===id,'missing RMI payment');
      if(ctx.phase==='interrupt'){note('interrupted',{itemId:d.itemId,actionId:ctx.actionId,chargesRetained:wand});return;}
      if(wand){missileEffect(ctx,d.targets,ref(p.info?.print==='DMG'?'legacy-missile':'missile'),d.itemId);return;}
      const now=activation(id,d);
      if(!now){note('activation-lost',{itemId:d.itemId,actionId:ctx.actionId});return;}
      if(p.effect==='healing'){
        const target=body(d.target);need(conscious(target)&&!resting(d.target),'execution gap: healing non-active creature lifecycle unbound');
        const before=target.hp,faces=[dice.die(4),dice.die(4)];
        store.change(d.itemId,{endReason:'consumed'});if(p.channel==='bonus')a.bonus=false;
        healAmount(target,faces[0]+faces[1]+2);
        note('healed',{actorId:id,target:d.target,itemId:d.itemId,faces,before,after:target.hp,actionId:ctx.actionId});
      }else{
        need(now.x.charges===1,'pearl use no longer available');
        const before=a.slots[d.rank-1];store.change(d.itemId,{charges:0});a.slots[d.rank-1]++;
        note('slot-restored',{actorId:id,itemId:d.itemId,rank:d.rank,before,after:a.slots[d.rank-1],actionId:ctx.actionId});
      }
    }};
  const charge={...meta('loot:rmi-charge',rmi?.rules.tinker.ref.sourceId??fixture),precheck(o,d){
    need(rmi&&onTurn(o.actorId)&&noTransit(o.actorId)&&sameFields(d,['adapterId','itemId','rank']),'no RMI Charge lane');
    const m=people.get(o.actorId),claim={rmi:'charge',itemId:d.itemId,rank:d.rank};
    need(m.io.enumerate({actorId:m.id,claim},m.io.snapshot()).length,'no own RMI item and slot payment');
    return {channel:'bonus',duration:6,payment:{timing:'start',claim}};
  },resolve:()=>({ok:true})};
  const spell={...meta('loot:cast',ref('missile')),precheck(o,d){
    need(onTurn(o.actorId)&&sameFields(d,['adapterId','grantId','spell','route','rank','target'])&&noTransit(o.actorId)&&d.spell==='Magic Missile'&&
      d.route==='slot'&&missileTargets(o.actorId,[d.target]),'unbound ordinary cast');
    return people.get(o.actorId).io.plan(o,d);
  },resolve:()=>({ok:true,apply:true}),apply(ctx){
    need(ctx.paid,'no native slot payment');
    missileEffect(ctx,Array(ctx.attempt.rank+2).fill(ctx.attempt.target),ref('missile'),null);
  }};
  const interaction=new Map();
  const adapters=inventory.adapters({...meta('unused',turns.evidence.rules.yourTurn.sourceId),timing({actorId,kind,itemId}){
    need(!moving.size,'item handling during intermediate movement is unbound');
    const rest=resting(actorId);
    if(rest){
      need(rest.kind==='long'&&rest.activity==='light'&&itemId==='tools:'+actorId&&['hold','stow'].includes(kind),'item handling during rest is unbound');
      return {channel:'free',duration:0};
    }
    const turn=session.currentTurn(actorId);need(turn,'item handling requires own turn');
    if(inventory.inspect(itemId)?.shield){need(['hold','stow'].includes(kind),'shield transfer outside this slice');return {channel:'main',duration:6};}
    return interaction.get(actorId)===turn.id?{channel:'main',duration:6}:{channel:'free',duration:0};
  }}).map(adapter=>({...adapter,begin:()=>({ok:true,apply:true}),apply(ctx,decision){
    if(ctx.phase==='begin'){
      const turn=session.currentTurn(ctx.actorId);
      if(turn&&ctx.plan.channel==='free')interaction.set(ctx.actorId,turn.id);
      return;
    }
    adapter.apply(ctx,decision);
    const x=inventory.inspect(ctx.attempt.itemId);
    if(adapter.id==='inventory:take'&&x?.provenance&&x.acquired===null){
      store.recordTake(x.id,ctx.actorId,ctx.actionId);
      note('acquired',{pool:x.provenance.pool,origin:x.provenance.origin,subject:x.provenance.subject,actionId:ctx.actionId,items:[x.id],sourceRef:x.sourceRef});
    }
    if(x?.shield)body(ctx.actorId).p.ac=x.held?18:16;
  }}));
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'camp'})),
    sourceSnapshot:party.sourceSnapshot,turnAuthority:turns,geometry:{sense:()=>[]},knowledgeView:id=>local(id).map(x=>({sourceRef:fixture,...x})),
    zones:(mode==='forge'?sites:['camp']).map(id=>({id,sourceRef:fixture})),edges,
    mechanismEvents:()=>[...queued.splice(0),...(rmi?.drain()??[])],
    adapters:[...adapters,world,walk,search,activate,charge,spell,...party.actors.flatMap(m=>m.scribing?.adapters()??[]),...(rmi?[rmi.adapter]:[])]});
  inventory.bindSession(session);store=inventory.bindLoot(session);
  session.schedule(issueWorld('dawn',nextDawn));
  if(rmi)session.schedule(rmi.configureCalendar({origin:DAWN,period:DAY,sourceRef:fixture+':dawn'}));
  for(const [i,c] of opening.entries())admit({pool:'initial:'+i,origin:mode==='tofw'?'module-initial':'fallback-initial',
    items:[c.item],holder:c.actorId,personal:true,sourceRef:ref(mode==='tofw'?'grant:tofw-initial':'initial')});

  const ownTurn=id=>{
    need(noTransit(id),'no current conscious active PC turn');
    if(!session.currentTurn(id)){const at=session.nextOwnTurnAt(id);session.scheduleOwnTurn({actorId:id,at,sourceRef:fixture});session.advanceTo(at);}
    return session.currentTurn(id);
  };
  const run=(id,d,{turn=true}={})=>{
    if(turn)ownTurn(id);
    const q=session.quotes(id,d)[0];if(!q)return null;
    const at=clock(),actionId=session.start(q);session.advanceTo(at+q.duration);
    return session.audit().findLast(e=>e.actionId===actionId&&['completion','failure','interruption'].includes(e.type))??{actionId};
  };
  const item=(id,kind,itemId,to)=>run(id,{adapterId:'inventory:'+kind,itemId,...(to?{to}:{})},{turn:!resting(id)});
  const close=id=>{const t=session.currentTurn(id);if(t)session.advanceTo(t.at+6);};
  function beginAttuning(id,itemId){
    const x=store.inspect(itemId);need(canAttune(id,x)&&!onTurn(id),'no legal attunement start');
    const baseline=inventory.history().length;
    party.rests.begin(id,'short');attunements.set(id,{itemId,at:clock(),baseline});
  }
  function finishAttuning(id){
    const w=attunements.get(id),period=resting(id);
    need(w&&period?.kind==='short'&&period.startedAt===w.at&&clock()-w.at>=3600,'no uninterrupted dedicated short rest');
    const x=store.inspect(w.itemId);
    const continuous=x?.alive&&x.held&&x.holder===id&&!inventory.history().slice(w.baseline).some(e=>
      e.itemId===x.id&&['give','take','drop','stow','hold'].includes(e.kind));
    const result=applyDedicatedRest(body(id),()=>party.rests.apply(party.rests.finish(id).recovery));
    attunements.delete(id);
    need(result.status==='applied','no actual short rest recovery');
    if(body(id).p.cls==='Wizard')note('declined-arcane-recovery',{actorId:id,restId:result.event.id,
      sourceRef:ref('arcane-recovery'),purpose:'attunement'});
    if(!continuous||!canAttune(id,x))return false;
    store.change(x.id,{attunedTo:id});note('attuned',{itemId:x.id,actorId:id,restId:result.event.id,sourceRef:ref('attunement')});return true;
  }
  function claimFallback(parcelId,holder){
    const parcel=earned.get(parcelId),pool='earned:'+parcelId;
    need(mode==='fallback'&&parcel&&!stockIds.has(pool)&&clock()>=parcel.notBefore&&noTransit(holder)&&zone(holder)==='camp'&&
      fallbackWitness({parcelId,holder,now:clock()})===true,'unearned or unavailable parcel');
    const next=new Map(usedEarned),cap=rules.earned[tier-1].counts;
    for(const k of parcel.items){const rarity=def(k).rarity,n=(next.get(rarity)??0)+1;
      need(n<=cap[rarity],'earned party tier/rarity budget exceeded');next.set(rarity,n);}
    const ids=admit({pool,origin:'fallback-earned',items:parcel.items,holder,sourceRef:ref('earned')});
    next.forEach((n,k)=>usedEarned.set(k,n));return ids;
  }
  function confirmVaultHandoff(holder,item){
    need(mode==='vault'&&!vaultReceipt&&noTransit(holder)&&clock()<DAY&&vaultWitness({holder,now:clock()})===true,'no actual timely Golden Vault handoff');
    const d=def(item);need(d.print==='DMG'&&d.rarity===rules.overrides.vault.rarity,'invalid approved award choice');
    vaultReceipt={at:clock(),holder,deliveryAt:DAY+DAWN}; // Project hour, not printed
    session.schedule(issueWorld('vault',vaultReceipt.deliveryAt,{holder,item}));return copy(vaultReceipt);
  }
  function receiveEscortReward(holder){
    need(mode==='forge'&&!stockIds.has('forge:escort')&&noTransit(holder)&&zone(holder)==='camp'&&clock()>=DAY&&
      escortWitness({holder,now:clock()})===true,'prisoner return and safe handoff not established');
    return admit({pool:'forge:escort',origin:'module-earned',holder,items:['legacy-healing','legacy-healing'],sourceRef:ref('prisoners')});
  }
  function lose(itemId,reason){
    need(store.inspect(itemId)?.alive&&typeof reason==='string'&&reason,'no live external object to lose');
    session.schedule(issueWorld('loss',clock(),{itemId,reason}));session.advanceTo(clock());
  }
  const player=id=>{
    need(roster.has(id),'unknown player seat');
    return Object.freeze({observe:()=>session.view(id).observation,propose:()=>session.view(id),
      items:()=>local(id),book:()=>people.get(id).scribing?.view()??null});
  };
  const referee=()=>copy({mode,partyId,level:partyLevel,tier,at:clock(),counts:{initial:[...usedInitial],earned:Object.fromEntries(usedEarned)},
    stock:store.items(),history:log,rmi:rmi?.inspect()??null,rankEligible:false,unboundPriorInventory:true});
  return Object.freeze({party,people,session,inventory,clock,player,referee,run,item,ownTurn,close,
    beginAttuning,finishAttuning,claimFallback,confirmVaultHandoff,receiveEscortReward,lose,
    stockFor:pool=>copy(stockIds.get(pool)??[])});
}

// These are conditional scenarios, not campaign-wide bounds or probabilities.
export function availabilityDiagnostic(){
  const report={scope:'local conditional availability only; not global bounds, rates or task scores',inputs:rules.inputs};
  for(const upper of [false,true]){
    const forge=openLootScene({mode:'forge',legacyWandCharges:upper?7:null,foundryWitness:()=>upper});
    for(const to of ['shrine','den','hoard']){
      forge.run('Wizard',{adapterId:'loot:walk',to});forge.run('Wizard',{adapterId:'loot:search'});
      forge.run('Wizard',{adapterId:'loot:walk',to:'camp'});
    }
    const fallback=openLootScene({mode:'fallback',initial:upper?[{actorId:'Wizard',item:'healing'}]:[],
      parcels:[{id:'checkpoint',notBefore:60,items:['wand','pearl','shatter-scroll']}],fallbackWitness:()=>upper});
    fallback.session.advanceTo(60);if(upper)fallback.claimFallback('checkpoint','Wizard');
    const snapshot=h=>{const r=h.referee();return {at:r.at,level:r.level,tier:r.tier,counts:r.counts,
      physical:r.stock.filter(x=>x.alive).map(x=>({uid:x.uid,spellUid:x.spellUid,holder:x.holder,zone:x.zone,owner:x.owner,
        origin:x.provenance.origin,acquiredAt:x.acquired?.at??null,charges:x.charges,attunedTo:x.attunedTo})),
      classCreated:r.rmi?.items.filter(x=>x.alive).length??0,prior:'not reconstructed'};};
    report[upper?'upper':'lower']={module:snapshot(forge),fallback:snapshot(fallback)};
  }
  return report;
}
if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url&&process.argv[2]==='--diagnostic')
  console.log(JSON.stringify(availabilityDiagnostic(),null,2));
