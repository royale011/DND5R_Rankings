// Bounded actual workshop: all people at the bench are within five feet and
// unobstructed sight; the screened area is opaque and outside touch. This is
// authored geometry, not a general same-zone distance rule or campaign loot.
import {openParty} from './party_source.mjs';
import {Actor,Dice} from './native.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationState,createInformationResolver} from './information.mjs';
import {AdventureSession} from './rmi-session.mjs';
import {registerOwnTurns} from './rmi-own-turns.mjs';
const IDS=['Artificer','Fighter','Barbarian','Rogue'],WWM='Wand of Magic Missiles|XDMG';
const need=(x,m)=>{if(!x)throw Error(m);};
const clone=x=>structuredClone(x);

export function workshop({seed=2,voice=true}={}){
  let session;
  const moving=new Set();
  const clock=()=>session?.now??0,locate=id=>session?session.position(id).at:'bench';
  const inventory=createCastingInventory({clock,locate,withinReach:({actorId,at})=>!moving.size&&locate(actorId)==='bench'&&at==='bench',
    accepts:to=>{const r=party.rests.state(to).active;return !r||r.activity==='light';},
    actors:IDS.map(id=>({id,hands:2,canSpeak:voice,wearingArmor:true,sourceRef:'fixture:source-party-workshop'})),
    items:[{id:'tools',kind:'plain',uid:"Tinker's Tools|XPHB",holder:'Artificer',sourceRef:'fixture:existing-tinker-tools'},
      {id:'shield',kind:'plain',uid:'Shield|XPHB',shield:true,holder:'Artificer',held:true,sourceRef:'fixture:source-normal-shield'}]});
  const dice=new Dice(seed),party=openParty({clock,dice,members:IDS.map(id=>({id,pick:`${id}:6:0:0:0:0`,
    inventory:inventory.forActor(id),lastLongRestFinished:null})),createInformationState,
    bindInformation:state=>createInformationResolver({state,adapters:{now:clock}})});
  const people=new Map(party.actors.map(m=>[m.id,m])),world=party.rmiWorlds[0];
  need(party.rmiWorlds.length===1&&party.actors.every(m=>m.actor instanceof Actor),'one actual source workshop required');
  for(const m of party.actors){
    const descriptor=Object.getOwnPropertyDescriptor(m.actor,'incapacitated');
    need(!descriptor||descriptor.configurable&&typeof descriptor.value==='boolean','unbound overlapping condition provider');
    let independent=descriptor?.value??false;
    Object.defineProperty(m.actor,'incapacitated',{enumerable:true,configurable:false,
      get:()=>independent||party.rests.state(m.id).active?.activity==='sleep',
      set:value=>{need(typeof value==='boolean','invalid independent incapacity');independent=value;}});
  }
  const turns=registerOwnTurns(party),records=[],pending=new Map(),freeInteraction=new Map();
  const originalAC=people.get('Artificer').actor.p.ac,shieldAC=world.rules.shield.row.ac;
  need(originalAC===18&&shieldAC===2,'unreviewed original standard EFA6 armor/shield calculation');
  const meta={edition:party.edition,sourceRef:world.rules.replicate.ref.sourceId,testRefs:['tests/adventure_rmi.mjs']};
  const declaration=(o,d)=>{
    need(o.actorId===d.actorId||d.actorId===undefined,'foreign actor declaration');
    const m=people.get(o.actorId),item=inventory.inspect(d.itemId);
    need(!moving.size,'execution gap: new declarations during unbound intermediate path geometry');
    need(m.rmi.view().context.sourceCurrent&&m.rmi.view().context.lifeBound,'execution gap: current source Actor/life context is unbound');
    need(!m.actor.rageOn,'Rage prevents casting the item spell');
    need(!party.rests.state(m.id).active,'casting/active tinkering while resting is not bound in this workshop');
    need(item?.alive&&item.uid===WWM&&item.holder===m.id&&item.held,'actual held Wand required');
    need(Number.isSafeInteger(d.charges)&&d.charges>=1&&d.charges<=3,'the XDMG wand spends only 1–3 charges');
    need(Array.isArray(d.targets)&&d.targets.length===d.charges+2&&d.targets.every(id=>people.has(id)&&locate(id)==='bench')&&locate(m.id)==='bench',
      'declared visible creatures and one target per actual dart required');
    return m;
  };
  const cast={...meta,sourceRef:world.rules.items[WWM].ref.sourceId,id:'rmi:cast',propose:()=>[],
    precheck(o,d){declaration(o,d);return {channel:'main',duration:6,payment:null,onInterrupt:true};},
    begin(ctx){
      const m=people.get(ctx.actorId),req={actorId:m.id,claim:{rmi:'cast',itemId:ctx.attempt.itemId,charges:ctx.attempt.charges}};
      // Affordability is resolved only after the real Magic action is reserved.
      // A quotation never probes the private actual remaining-charge count.
      const snapshot=m.io.snapshot(),q=m.io.enumerate(req,snapshot)[0];
      if(!q)return {ok:false,reason:'the actual item cannot pay this activation'};
      pending.set(ctx.actionId,{req,q,snapshot});return {ok:true,apply:true};
    },resolve(ctx){return {ok:true,apply:true};},interrupt:()=>({ok:true,apply:true}),
    apply(ctx){
      const m=people.get(ctx.actorId);
      if(ctx.phase==='begin'){
        const p=pending.get(ctx.actionId);need(p&&m.io.commit(p.req,{...p.q,expectedVersion:p.snapshot.version,actionId:ctx.actionId,phase:'start'}),'source item payment changed');
        pending.delete(ctx.actionId);records.push({kind:'paid',actorId:m.id,actionId:ctx.actionId,at:clock(),cost:p.q.cost});return;
      }
      const paid=world.paid(ctx.actionId);need(paid?.actorId===m.id,'no actual paid Wand activation');
      if(ctx.phase==='interrupt'){records.push({kind:'interrupted',actionId:ctx.actionId,at:clock(),chargesRetained:true});return;}
      const unresolved=[...new Set([m.id,...ctx.attempt.targets])].filter(id=>moving.has(id));
      if(unresolved.length){
        records.push({kind:'cast-geometry-gap',actorId:m.id,actionId:ctx.actionId,at:clock(),
          originalTargets:ctx.attempt.targets,movingActors:unresolved,chargesRetained:true,damageAdjudicated:false});
        throw Error('execution gap: paid spell resolves during unbound intermediate path geometry');
      }
      const targets=ctx.attempt.targets.filter(id=>locate(m.id)==='bench'&&locate(id)==='bench'&&!people.get(id).actor.dead),unique=[...new Set(targets)];
      if(targets.length!==ctx.attempt.targets.length)records.push({kind:'target-lost',actionId:ctx.actionId,at:clock(),
        originalTargets:ctx.attempt.targets,resolvedTargets:targets,chargesRetained:true});
      if(!targets.length)return;
      // Source-controlled recipients have no acquired magic defenses. A new
      // defense/effect provider needs its own binding; never refund/retarget.
      for(const id of unique){const t=people.get(id),a=t.actor;
        if(!['Fighter','Barbarian','Rogue'].includes(a.p.cls)||a.p.level!==6||a.p.short||a.p.named||a.p.gear.size||
          a.hit!==Actor.prototype.hit||a.con||a.temp||a.prayer||a.barrierPool>0||a.hp<=0||
          Object.entries(a.special??{}).some(([k,v])=>!['onTurn','ownerTurns'].includes(k)&&v!==false&&v!==null&&v!==0&&v!==undefined))
          throw Error('execution gap: target defense/concentration/zero-HP lifetime is outside the positive-HP source workshop');
      }
      const hits=targets.map(id=>({id,face:dice.die(4)})),byTarget=new Map();
      for(const h of hits)byTarget.set(h.id,(byTarget.get(h.id)??0)+h.face+1);
      if([...byTarget].some(([id,damage])=>damage>=people.get(id).actor.hp)){
        records.push({kind:'damage-event-gap',actionId:ctx.actionId,at:clock(),hits,
          pendingDamage:[...byTarget].map(([id,damage])=>({id,damage,hp:people.get(id).actor.hp})),paid:true,hpAdjudicated:false});
        throw Error('execution gap: actual rolled darts reach zero HP; per-dart damage/death event granularity is not bound');
      }
      const changes=[];
      for(const [id,damage] of byTarget){const a=people.get(id).actor,before=a.hp;a.hit(damage,dice);changes.push({id,before,damage,after:a.hp,method:'Actor.hit'});}
      records.push({kind:'magic-missile',at:clock(),actorId:m.id,actionId:ctx.actionId,hits,changes,sourceRef:world.rules.missile.ref,
        damageRule:world.rules.damage.ref,eachDartRoll:true,componentsWaivedBy:world.rules.itemUse.ref});
      for(const change of changes){
        const before=party.rests.state(change.id).active;
        if(!before||change.before===change.after)continue;
        const receipt=party.rests.interrupt(change.id,{kind:'damage',damage:change.before-change.after,
          sourceRef:world.rules.missile.ref.sourceId});
        records.push({kind:'rest-interrupted-by-damage',actorId:change.id,actionId:ctx.actionId,at:clock(),
          damage:change.before-change.after,restKind:before.kind,activity:before.activity,
          state:party.rests.state(change.id),sourceRef:world.rules.longRest.ref});
        if(receipt){
          // This is the authority's same-tick opaque receipt, not a synthetic
          // completed rest or a new recovery/reset implementation.
          const a=people.get(change.id).actor,hpBefore=a.hp,hitDiceBefore=a.hd,recovery=party.rests.apply(receipt);
          records.push({kind:'interrupted-rest-recovery',actorId:change.id,actionId:ctx.actionId,at:clock(),
            status:recovery.status,event:recovery.event,hpBefore,hpAfter:a.hp,hitDiceBefore,hitDiceAfter:a.hd});
          need(recovery.status==='applied','execution gap: earned interrupted-rest recovery was not applied');
        }
      }
    }};
  const charge={...meta,sourceRef:world.rules.tinker.ref.sourceId,id:'rmi:charge',propose:()=>[],precheck(o,d){
    need(!moving.size,'execution gap: intermediate path contact geometry is unbound');
    const m=people.get(o.actorId),claim={rmi:'charge',itemId:d.itemId,rank:d.rank};
    need(m.rmi.view().context.sourceCurrent&&m.rmi.view().context.lifeBound,'execution gap: current source Actor/life context is unbound');
    const q=m.io.enumerate({actorId:m.id,claim},m.io.snapshot())[0];need(q,'no actual own-item Charge payment');
    return {channel:'bonus',duration:6,payment:{timing:'start',claim}};
  },begin:()=>({ok:true}),resolve:()=>({ok:true})};
  const spell={...meta,sourceRef:world.rules.casting.ref.sourceId,id:'ordinary:cast',propose:()=>[],precheck:(o,d)=>people.get(o.actorId).io.plan(o,d),begin:()=>({ok:true}),
    resolve:()=>({ok:true})}; // payment-only ordinary spell control; no healing effect claimed
  const move={...meta,id:'workshop:screen',propose:()=>[],precheck(o){
    const a=people.get(o.actorId).actor;
    need(!moving.size&&locate(o.actorId)==='bench'&&Number.isSafeInteger(a.exhaust)&&a.p.speed-5*a.exhaust>=30,
      'execution gap: this authored 15-foot/3-second path needs its normal source movement and no concurrent path');
    return {channel:'movement',duration:3,payment:null,onInterrupt:true};},begin:()=>({ok:true,apply:true}),
    resolve:ctx=>({ok:true,apply:true,effects:[{kind:'transfer',mode:'movement',edgeId:'screen',from:'bench',to:'screened',ids:[ctx.actorId],capacity:1,loads:[{id:ctx.actorId,units:1}]}]}),
    interrupt:()=>({ok:true,apply:true}),apply(ctx){
      if(ctx.phase==='begin')moving.add(ctx.actorId);
      else if(ctx.phase==='resolve')moving.delete(ctx.actorId);
      else throw Error('execution gap: interrupted path has unresolved intermediate position');
    }};
  const deathBoundary={...meta,id:'workshop:life-boundary',propose:()=>[],precheck(){throw Error('authority boundary only');},
    begin:()=>({ok:false}),resolve:()=>({ok:false}),
    world(ctx){need(people.has(ctx.attempt.person),'actual source person required');return {ok:true,apply:true,interruptActors:[ctx.attempt.person],reason:'declared native death boundary'};},
    apply(ctx){people.get(ctx.attempt.person).actor.dead=true;records.push({kind:'native-death-state-boundary',person:ctx.attempt.person,at:clock(),causeExecuted:false});}};
  const itemAdapters=inventory.adapters({...meta,sourceRef:turns.evidence.rules.yourTurn.sourceId,timing:({actorId,kind,itemId})=>{
    need(!moving.size,'execution gap: intermediate path object contact is unbound');
    const rest=party.rests.state(actorId).active;
    if(rest){need(rest.kind==='long'&&rest.activity==='light'&&['hold','stow','drop'].includes(kind)&&itemId==='tools',
      'only explicit tool handling during declared light activity is bound');return {channel:'free',duration:0};}
    const turn=session.currentTurn(actorId);need(turn,'ordinary item handling needs the actual workshop own-turn window');
    if(itemId==='shield'){
      need(actorId==='Artificer'&&['hold','stow'].includes(kind),'execution gap: only actual don/doff of this owned normal shield is bound');
      return {channel:'main',duration:6};
    }
    const used=freeInteraction.get(actorId)===turn.id;
    return used?{channel:'main',duration:6}:{channel:'free',duration:0};
  }}).map(adapter=>({...adapter,begin:()=>({ok:true,apply:true}),apply(ctx,decision){
    if(ctx.phase==='begin'){
      const turn=session.currentTurn(ctx.actorId);
      if(ctx.plan.channel==='free'&&turn)freeInteraction.set(ctx.actorId,turn.id);
      return;
    }
    adapter.apply(ctx,decision);
    if(ctx.attempt.itemId==='shield'){
      const held=inventory.inspect('shield').held,a=people.get('Artificer').actor;
      a.p.ac=originalAC-shieldAC+(held?shieldAC:0);
      records.push({kind:'shield-state',at:clock(),held,ac:a.p.ac,sourceRef:world.rules.shield.ref,timingRef:world.rules.shieldTiming.ref});
    }
  }}));
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'bench'})),
    sourceSnapshot:party.sourceSnapshot,turnAuthority:turns,mechanismEvents:()=>world.drain(),knowledgeView:()=>[],geometry:{sense:()=>[]},
    zones:['bench','screened'].map(id=>({id,sourceRef:'fixture:bounded-workshop-geometry'})),
    edges:[{id:'screen',from:'bench',to:'screened',sourceRef:'fixture:short-path-behind-opaque-screen'}],
    adapters:[world.adapter,cast,charge,spell,move,deathBoundary,...itemAdapters]});
  inventory.bindSession(session);
  session.schedule(world.configureCalendar({origin:21600,period:86400,sourceRef:'fixture:workshop-sunrise-six-hours-after-epoch'}));
  const ownTurn=id=>{const current=session.currentTurn(id);if(current)return current;
    const at=session.nextOwnTurnAt(id);session.scheduleOwnTurn({actorId:id,at,sourceRef:'fixture:six-second-workshop-window'});session.advanceTo(at);return session.currentTurn(id);};
  const run=(id,d)=>{const q=session.quotes(id,d)[0];need(q,'no legal current workshop declaration');const actionId=session.start(q);session.advanceTo(clock()+q.duration);return actionId;};
  // Guard every actual entry into sleep, including the exposed authority's
  // resume/activity paths. This slice has no automatic falling-object/drop
  // event, so refusal precedes even rest.sync and preserves the old period.
  const sleepBound=id=>need(inventory.forActor(id).read().held.length===0,
    'execution gap: entering sleep with held items needs a bound drop; explicitly stow/drop tools or doff the shield first');
  const restBegin=party.rests.begin.bind(party.rests),restResume=party.rests.resume.bind(party.rests),restActivity=party.rests.activity.bind(party.rests);
  Object.defineProperties(party.rests,{
    begin:{value(id,kind,{activity=kind==='long'?'sleep':'light'}={}){
      if(activity==='sleep')sleepBound(id);return restBegin(id,kind,{activity});}},
    resume:{value(id,{activity='sleep'}={}){
      if(activity==='sleep')sleepBound(id);return restResume(id,{activity});}},
    activity:{value(id,next){if(next==='sleep')sleepBound(id);return restActivity(id,next);}}
  });
  const beginRest=id=>{need(!session.currentTurn(id),'close this actual own-turn window before resting');
    need(people.get(id).rmi.view().context.lifeBound,'execution gap: invalid native Exhaustion/life before rest');
    return party.rests.begin(id,'long');};
  const light=id=>party.rests.activity(id,'light');
  const finishRest=id=>party.rests.apply(party.rests.finish(id).recovery).event;
  return Object.freeze({party,session,inventory,dice,world,people,records,ownTurn,run,beginRest,light,finishRest,
    view:id=>({session:session.view(id),items:people.get(id).rmi.view()}),
    sourceScope:'Explicit initial tools/shield, no previous RMI items; controlled source martial recipients. No campaign acquisition, other item effects, unknown defenses or complete combat/death lifecycle.'});
}
