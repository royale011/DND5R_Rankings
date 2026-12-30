// Source RMI authority. This is not the declarative InventoryAudit. Its items
// are the casting inventory's actual objects, its slots the original Actor's.
import {check,digest} from './live_actor.mjs';
import {bindRmiInventory,hasCastingInventory} from './casting_inventory.mjs';
const states=new WeakMap(),WWM='Wand of Magic Missiles|XDMG';
const MATERIALIZED=new Set([WWM,'Alchemy Jug|XDMG','Cap of Water Breathing|XDMG','Goggles of Night|XDMG']);
const freeze=x=>{if(x&&typeof x==='object'&&!Object.isFrozen(x)){Object.values(x).forEach(freeze);Object.freeze(x);}return x;};
const clone=x=>freeze(structuredClone(x));
const no=reason=>({ok:false,reason});

export function bindRmi({sel,actor,inventory,baseIO,evidence,clock,dice,catalog,restState,consumeCreation,gaps}){
  if(!evidence||!hasCastingInventory(inventory))return null;
  const bridge=bindRmiInventory(inventory,actor),id=bridge.id;
  let s=states.get(bridge.key);
  if(!s){s={clock,dice,rules:evidence.rules,people:new Map(),creators:new Map(),history:[],pending:[],serial:0,
    due:new Map(),dawns:new Map(),usedDawns:new Set(),paid:new Map()};states.set(bridge.key,s);}
  check(s.clock===clock&&s.dice===dice&&!s.people.has(id),'one live RMI world per physical inventory');
  for(const [k,v] of Object.entries(evidence.rules))if(k!=='items')catalog.verifySource(v.ref);
  for(const v of Object.values(evidence.rules.items))catalog.verifySource(v.ref);
  const row={sel,actor,bridge,baseIO,restState,consumeCreation,sourceClass:actor.p.cls,sourceLevel:actor.p.level};s.people.set(id,row);
  const note=(kind,detail)=>s.history.push(clone({kind,at:clock(),...detail}));
  const gap=reason=>{gaps.add(JSON.stringify({actorId:id,profileRef:sel.sourceId,resource:'Replicate Magic Item',reason}));throw Error('execution gap: '+reason);};
  const sourceCurrent=()=>actor.p.cls===row.sourceClass&&actor.p.level===row.sourceLevel;
  const lifeBound=()=>Number.isSafeInteger(actor.exhaust)&&actor.exhaust>=0&&actor.exhaust<=5;
  const live=()=>sourceCurrent()&&lifeBound()&&!actor.dead&&actor.hp>0&&!actor.incapacitated&&!actor.special?.incapacitated;
  if(sel.rmi){
    check(sel.identity==='Artificer'&&sel.rmi.sourceId===sel.sourceId&&actor.p.level===6&&sel.rmi.initialItems.length===0,
      'not the authenticated EFA6 initial RMI branch');
    const creator={...row,known:new Set(sel.rmi.knownPlans),capacity:sel.rmi.capacity,deathAt:null,revivalGap:false};
    s.creators.set(id,creator);
    const d=Object.getOwnPropertyDescriptor(actor,'dead');check(d?.configurable&&typeof d.value==='boolean','unbound creator life field');
    let dead=actor.dead;
    Object.defineProperty(actor,'dead',{enumerable:true,configurable:false,get:()=>dead,set(value){
      check(typeof value==='boolean','invalid actual creator life state');const old=dead;dead=value;
      if(value&&!old){
        if(creator.deathAt!==null){creator.revivalGap=true;s.pending.push({at:clock(),adapterId:'rmi:world',sourceRef:s.rules.replicate.ref.sourceId,kind:'gap',reason:'repeated creator death/revival lifetime is unbound'});return;}
        creator.deathAt=clock();
        for(const item of bridge.items().filter(x=>x.alive&&x.rmi.creatorId===id)){
          const days=dice.die(4),at=clock()+days*86400;item.rmi.deathAt=clock();item.rmi.expiresAt=at;
          s.due.set(item.id,at);s.pending.push({at,adapterId:'rmi:world',sourceRef:s.rules.replicate.ref.sourceId,kind:'expiry',itemId:item.id});
          note('creator-death-timer',{creator:id,itemId:item.id,days,at});
        }
        bridge.changed('rmi-creator-death',{creator:id});
      }else if(!value&&old){creator.revivalGap=true;s.pending.push({at:clock(),adapterId:'rmi:world',sourceRef:s.rules.replicate.ref.sourceId,kind:'gap',reason:'creator revival and pending expiry interaction is unbound'});}
    }});
  }

  function create(event,plans){
    const c=s.creators.get(id);check(c,'no source RMI creator');
    if(!sourceCurrent())gap('current class/level differs from the authenticated initial RMI Actor');
    check(row.finished?.event===event&&event.at===clock()&&!restState().active,'not the current actually completed RMI rest');
    check(!actor.dead&&actor.hp>0,'creator not living at this completed rest');
    if(!lifeBound())gap('actual Exhaustion/life state is not bound');
    if(row.finished.incapacitated||actor.incapacitated||actor.special?.incapacitated)gap('positive-HP Incapacitated needs an actual consciousness provider for non-action creation; not a generic rules prohibition');
    if(c.revivalGap)gap('creator revival lifecycle is unresolved');
    const currentTool=bridge.toolWitness();
    check(bridge.hasSession()&&row.finished?.event===event&&row.finished.tool&&
      currentTool?.id===row.finished.tool.id&&currentTool.revision===row.finished.tool.revision,
      'actual Tinker tools must be in hand at this rest finish and remain the same unchanged qualification');
    check(Array.isArray(plans)&&plans.length<=c.capacity&&new Set(plans).size===plans.length&&plans.every(p=>c.known.has(p)),
      'at most three different actually known plans');
    for(const p of plans)if(!MATERIALIZED.has(p))gap('known plan materialization/effect not yet bound: '+p);
    if(plans.some(p=>bridge.items().some(x=>x.alive&&x.rmi.creatorId===id&&x.uid===p)))
      gap('same-plan copies across rests remain outside this limited distinct-active-plan binding');
    consumeCreation(event); // opaque genuine current LR; validation above did not consume it
    const made=[];
    for(const uid of plans){
      const active=bridge.items().filter(x=>x.alive&&x.rmi.creatorId===id).sort((a,b)=>a.rmi.order-b.rmi.order);
      if(active.length>=c.capacity){const old=active[0];bridge.retire(old.id,'oldest-RMI-capacity');note('oldest-vanished',{creator:id,itemId:old.id});}
      const definition=s.rules.items[uid],serial=++s.serial,charges=uid===WWM?7:null;
      const item=bridge.create({id:`rmi:${id}:${serial}`,uid,sourceRef:s.rules.replicate.ref.sourceId,
        rmi:{creatorId:id,plan:uid,order:serial,createdAt:clock(),restId:event.id,featureRef:s.rules.replicate.ref,
          definitionRef:definition.ref,charges,maximum:charges,focus:definition.row.type==='WD|XDMG',
          attunementRequired:false,effectBound:uid===WWM,custodyRevision:0,foreignCustody:false,
          knowledge:charges===null?null:{[id]:{min:charges,max:charges,at:clock(),custodyRevision:0}},expiresAt:null}});
      made.push(item.id);note('created',{creator:id,itemId:item.id,uid,eventId:event.id,charges,
        sameActor:true,actionCost:'none',scope:uid===WWM?'held item spell and Charge':'physical instance only; use/wear effects unbound'});
    }
    return clone({actorId:id,eventId:event.id,at:clock(),created:made});
  }

  function enumerate(req,snapshot){
    const c=req?.claim;
    if(!c?.rmi)return baseIO.enumerate(req,snapshot);
    if(req.actorId!=null&&req.actorId!==id)return [];
    if(snapshot?.version!==baseIO.snapshot().version||!live())return [];
    const item=bridge.item(c.itemId);if(!item?.alive||!item.rmi)return [];
    if(c.rmi==='cast'){
      if(actor.rageOn||item.uid!==WWM||!bridge.held(item.id)||!Number.isSafeInteger(c.charges)||c.charges<1||c.charges>3||item.rmi.charges<c.charges)return [];
      return [{path:JSON.stringify(['rmi-cast',item.id,c.charges]),cost:{kind:'rmi-cast',itemId:item.id,spell:'Magic Missile',charges:c.charges,
        rank:c.charges,darts:c.charges+2,channel:'main',duration:6,components:{verbal:false,somatic:false,materials:[]},
        slotRank:null,sourceRef:item.rmi.definitionRef,castingRef:s.rules.itemUse.ref,spellRef:s.rules.missile.ref}}];
    }
    if(c.rmi==='charge'){
      const cr=s.creators.get(id),rank=c.rank;
      if(!cr||item.rmi.creatorId!==id||item.rmi.charges===null||!bridge.touching(item.id)||!actor.bonus||
        !Number.isSafeInteger(rank)||rank<1||rank>actor.slots.length||actor.slots[rank-1]<1)return [];
      return [{path:JSON.stringify(['rmi-charge',item.id,rank]),cost:{kind:'rmi-charge',itemId:item.id,rank,channel:'bonus',duration:6,
        spellcasting:false,sourceRef:s.rules.tinker.ref}}];
    }
    return [];
  }
  function commit(req,ticket){
    if(!req?.claim?.rmi)return baseIO.commit(req,ticket);
    const snap=baseIO.snapshot();if(ticket?.expectedVersion!==snap.version)return false;
    const q=enumerate(req,snap).find(q=>q.path===ticket.path&&digest(q.cost)===digest(ticket.cost));if(!q)return false;
    const item=bridge.item(q.cost.itemId),before=item.rmi.charges;
    const oldKnowledge=item.rmi.knowledge?.[id];
    const k=oldKnowledge?.custodyRevision===item.rmi.custodyRevision?oldKnowledge:{min:0,max:7};
    if(q.cost.kind==='rmi-charge'){
      const previous=actor.slots.slice(),slotTurn=actor.slotTurn;
      actor.slots[q.cost.rank-1]--;actor.bonus=false;
      item.rmi.charges=Math.min(item.rmi.maximum,before+q.cost.rank);
      item.rmi.knowledge[id]={min:Math.min(7,k.min+q.cost.rank),max:Math.min(7,k.max+q.cost.rank),at:clock(),custodyRevision:item.rmi.custodyRevision};
      note('charged-by-feature',{actorId:id,itemId:item.id,rank:q.cost.rank,before,after:item.rmi.charges,slotsBefore:previous,
        slotsAfter:actor.slots.slice(),slotTurnBefore:slotTurn,slotTurnAfter:actor.slotTurn,actionId:ticket.actionId});
    }else{
      item.rmi.charges-=q.cost.charges;
      item.rmi.knowledge[id]={min:Math.max(0,k.min-q.cost.charges),max:Math.max(0,k.max-q.cost.charges),at:clock(),custodyRevision:item.rmi.custodyRevision};
      const lastDie=item.rmi.charges===0?dice.die(20):null;
      if(lastDie===1)bridge.retire(item.id,'last-charge-destroyed');
      note('wand-paid',{actorId:id,itemId:item.id,before,after:item.rmi.charges,charges:q.cost.charges,lastDie,
        actionId:ticket.actionId,slotPayment:false});
      if(ticket.actionId)s.paid.set(ticket.actionId,{actorId:id,cost:q.cost});
    }
    bridge.changed(q.cost.kind,{itemId:item.id,actionId:ticket.actionId});return true;
  }
  const io={...baseIO,enumerate,commit};
  const view=()=>clone({knownPlans:sel.rmi?.knownPlans??null,initialHistory:sel.rmi?.history??null,model:sel.rmi?.model??null,
    context:{sourceCurrent:sourceCurrent(),lifeBound:lifeBound()},
    items:bridge.items().filter(x=>x.alive&&x.holder===id).map(x=>({id:x.id,uid:x.uid,held:x.held,creatorId:x.rmi.creatorId,
      charges:x.rmi.knowledge?.[id]?.custodyRevision===x.rmi.custodyRevision?x.rmi.knowledge[id]:null,
      lastWitness:x.rmi.knowledge?.[id]??null,requiresAttunement:false,effectBound:x.rmi.effectBound})),
    rankEligible:false,bounds:'Own RMI Wand focus path is bound; borrowed RMI focus is a coverage gap, not a claimed RAW ban. No legacy gear grants, unbound item effects, Drain, Transmute, live level replacement or general attunement authority.'});
  const world=s.world??{
    key:bridge.key,
    drain(){const xs=s.pending.splice(0);return xs;},
    configureCalendar({origin,period,sourceRef}){
      check(!s.calendar&&clock()===0&&Number.isSafeInteger(origin)&&origin>=0&&period===86400&&typeof sourceRef==='string'&&sourceRef,
        'one initial explicit 24-hour workshop calendar required');
      s.calendar={origin,period,sourceRef,index:0,nextAt:origin};
      const dawnId='workshop-dawn-0';s.dawns.set(dawnId,origin);
      return {adapterId:'rmi:world',sourceRef,at:origin,kind:'dawn',dawnId};
    },
    calendarView:()=>s.calendar?clone(s.calendar):null,
    adapter:{id:'rmi:world',edition:'source-rmi-clock-v1',sourceRef:s.rules.replicate.ref.sourceId,testRefs:['tests/adventure_rmi.mjs'],propose:()=>[],
      precheck(){throw Error('world lifetime is not a player declaration');},begin:()=>no('world only'),resolve:()=>no('world only'),
      world(ctx){
        const e=ctx.attempt;
        if(e.kind==='gap')return {ok:true,apply:true,payload:{gap:e.reason}};
        if(e.kind==='dawn'){check(s.dawns.get(e.dawnId)===ctx.now&&!s.usedDawns.has(e.dawnId),'unknown/replayed dawn');return {ok:true,apply:true};}
        if(e.kind==='expiry'){check(s.due.get(e.itemId)===ctx.now,'unissued expiry');return {ok:true,apply:true};}
        return no('unbound world event');
      },apply(ctx,d){
        const e=ctx.attempt;
        if(d.payload?.gap)throw Error('execution gap: '+d.payload.gap);
        if(e.kind==='expiry'){
          s.due.delete(e.itemId);const item=bridge.item(e.itemId);
          if(item?.alive){s.creators.get(item.rmi.creatorId).bridge.retire(item.id,'creator-death-expiry');note('expired',{itemId:item.id});}
        }else{
          s.usedDawns.add(e.dawnId);
          for(const item of bridge.items().filter(x=>x.alive&&x.uid===WWM)){
            const before=item.rmi.charges,die=before<7?dice.die(6):null;
            item.rmi.charges=die===null?7:Math.min(7,before+die+1);
            for(const k of Object.values(item.rmi.knowledge??{}))if(k.custodyRevision===item.rmi.custodyRevision){
              k.min=Math.min(7,k.min+2);k.max=Math.min(7,k.max+7);k.at=clock();
            }
            s.creators.get(item.rmi.creatorId).bridge.changed('rmi-dawn',{itemId:item.id,dawnId:e.dawnId});note('dawn-recharge',{itemId:item.id,dawnId:e.dawnId,before,die,after:item.rmi.charges});
          }
          const c=s.calendar;check(c&&c.nextAt===ctx.now,'not the actual workshop calendar boundary');
          c.index++;c.nextAt+=c.period;const dawnId='workshop-dawn-'+c.index;s.dawns.set(dawnId,c.nextAt);
          s.pending.push({adapterId:'rmi:world',sourceRef:c.sourceRef,at:c.nextAt,kind:'dawn',dawnId});
        }
      }},
    inspect:()=>clone({history:s.history,items:bridge.items()}),
    paid(actionId){const p=s.paid.get(actionId);s.paid.delete(actionId);return p;},
    people:s.people,rules:s.rules
  };
  s.world=world;
  return {io,world,captureLongRest(event){row.finished={event,tool:bridge.toolWitness(),incapacitated:!!actor.incapacitated||!!actor.special?.incapacitated};},
    public:Object.freeze({create:sel.rmi?create:undefined,view})};
}
