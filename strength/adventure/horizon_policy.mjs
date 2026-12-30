// Plans are declared before play. Only proposals shared at the table can
// inform another seat. No scores, DCs, future landing, or creature roster.
import {isDeepStrictEqual as same} from 'node:util';
import assert from 'node:assert/strict';
const casters=['wizard','warlock'];
const spell='Dimension Door';
export const intents=['same','save-pact','save-book'];
const plaza='square',camp='cove';

export function option(id,ranks,slots){
  const pool=[];
  for(const rank of [...new Set(ranks)].sort((a,b)=>a-b)){
    assert.ok(Number.isInteger(rank)&&rank>=4&&rank<=9);
    const n=slots[rank-1]??0;
    assert.ok(Number.isSafeInteger(n)&&n>=0);
    for(let j=0;j<n;j++)pool.push(rank);
  }
  if(pool.length<2)return null;
  const left=[...slots];
  for(const r of pool.slice(0,2))left[r-1]--;
  return {id,pay:pool.slice(0,2),remaining:left};
}

// Each list is an explicitly requested reserve of slot ranks, not extra
// casts, future loot or an exchange rate. Only charge newly lost options.
export function fits(left,request){
  const pool=[...left];
  for(const rank of [...request].sort((a,b)=>b-a)){
    assert.ok(Number.isInteger(rank)&&rank>=1&&rank<=9);
    const i=pool.findIndex((n,k)=>k>=rank-1&&n>0);
    if(i<0)return false;
    pool[i]--;
  }
  return true;
}
export function loss(offer,reserve){
  const need=reserve[offer.id]??[];
  const current=[...offer.remaining];
  for(const rank of offer.pay)current[rank-1]++;
  return fits(current,need)&&!fits(offer.remaining,need);
}
export function assign(intent,offers){
  assert.ok(intents.includes(intent)&&Array.isArray(offers));
  const ready=offers.filter(Boolean);
  assert.ok(ready.every(o=>casters.includes(o.id))&&new Set(ready.map(o=>o.id)).size===ready.length);
  // Pledge to save a pact slot or two rank-4 and two rank-5 slots.
  // Equivalent outcomes retain the original order. A sole feasible offer
  // can still be used if it leaves the requested reserve short.
  const reserve=intent==='save-book'?{wizard:[4,4,5,5]}:intent==='save-pact'?{warlock:[5]}:{};
  const available=casters.map(id=>ready.find(o=>o.id===id)).filter(Boolean);
  return available.find(o=>!loss(o,reserve))??available[0]??null;
}

export function bindTable(h,{routeFor,source,received}){
  const {operation,at,able,member,clock,leaseFor,load,strength,clean}=h;
  const notes=[];
  const present=(id,z)=>[id,'wizard','rogue'].every(i=>able(i)&&at(i)===z&&received(i)&&!leaseFor(i));
  function plan(id){
    const p=member(id), snap=p.io.snapshot();
    if(!routeFor(id)||!snap.state.prepared.includes(spell)||load(id)>strength(id)*15)return null;
    const choices=p.sourceInventory.filter(g=>g.resource===spell&&g.families?.includes('slot')&&
      g.printRef?.path+'#'+g.printRef?.pointer===source).flatMap(g=>
      p.io.enumerate({actorId:id,claim:{spell,grantId:g.grantId,route:'slot'}},snap));
    return option(id,choices.filter(x=>x.cost.channel==='main'&&x.cost.duration===6)
      .map(x=>x.cost.rank),snap.state.slots);
  }
  function offers(o){
    const id=o.actorId, zone=at(id);
    if(!casters.includes(id)||![plaza,camp].includes(zone)||!present(id,zone)||
       notes.some(n=>n.zone===zone&&n.id===id))return [];
    return [{to:'rogue',zone,offer:plan(id)}];
  }
  const talk=operation('offer-return-plan',source,{
    propose:offers,
    precheck(o,d){
      assert.ok(offers(o).some(q=>same(q,clean(d))));
      return {channel:'exclusive',duration:6,payment:null};
    },
    resolve(ctx){
      const {zone,offer}=ctx.attempt;
      return present(ctx.actorId,zone)&&same(offer,plan(ctx.actorId))?
        {ok:true,apply:true}:{ok:false,reason:'plan unavailable'};
    },
    apply(ctx){
      const {zone,offer}=ctx.attempt;
      notes.push({zone,at:clock(),id:ctx.actorId,action:ctx.actionId,offer});
    }
  });
  return {talk,view:id=>structuredClone(['wizard','rogue'].includes(id)?notes:notes.filter(n=>n.id===id)),
    promised:()=>notes.some(n=>n.zone===plaza&&n.id==='warlock'&&n.offer),
    report:()=>structuredClone(notes)};
}

// An appointment is set before the scout leaves. No one in town learns how
// long the inspection really took. The ordinary control is the village trip.
export function rendezvous(s,{turn,action,find,path,when,pending,report}){
  const id='rogue', stop='rest-stop', ids=['wizard','cleric','warlock',id];
  const meetAt=s.session.now+2*3600+15*60;
  if(!find(s.view(id),'journey',d=>d.to===camp))return false;
  s.journey([id],camp);
  if(!turn(id,when('hide',d=>d.channel==='bonus'))||
     !path(id,'B1','B2','B5-lock')||!turn(id,when('inspect-lock'))||
     !path(id,'B2','B1',camp))return false;
  if(s.session.now>meetAt)return false;
  s.session.advanceTo(meetAt);
  if(!pending()||!ids.every(i=>find(s.view(i),'journey',d=>d.to===stop)))return false;
  s.journey(ids,stop);  // Three from town, one from cove; same clock.
  if(!pending()||!ids.every(i=>s.view(i).observation.visible.at===stop))return false;
  if(report&&s.view(id).observation.visible.coveDay.scout.saw)return action(id,'report-lock');
  s.session.advanceTo(s.session.now+6);
  return pending();
}

// This is a sale of one physical item, without a reward advance. The stock
// begins on the square and is never obtainable by a generic pickup.
export function supplies(h,received){
  const {at,able,clock,holder,leaseFor,operation,clean,refreshInventory,store,load,strength}=h;
  const item='rogue-tools',customer='rogue';
  const receipts=[];
  const balance=()=>store.purse-receipts.reduce((sum,r)=>sum+r.cost,0);
  const ready=id=>id===customer&&at(id)===plaza&&received(id)&&able(id)&&
    !leaseFor(id)&&store.stock&&!receipts.length&&at(item)===plaza&&holder(item)===null&&
    balance()>=store.cost&&load(id)+store.lb<=strength(id)*15;
  const sale=operation('buy-tools',store.print,{
    propose:o=>ready(o.actorId)?[{item,cp:store.cost}]:[],
    precheck(o,d){
      assert.ok(this.propose(o).some(q=>same(q,clean(d))));
      return {channel:'exclusive',duration:store.seconds,payment:null};
    },
    resolve(ctx){
      if(!ready(ctx.actorId))return {ok:false,reason:'no sale'};
      return {ok:true,apply:true,effects:[{kind:'custody',entityId:item,at:plaza,
        fromHolder:null,toHolder:customer}],information:[{sourceRef:store.rule,item,cp:store.cost}]};
    },
    apply(ctx){
      receipts.push({at:clock(),action:ctx.actionId,who:customer,item,cost:store.cost,lb:store.lb});
      refreshInventory();
    }
  });
  return {sale,view:id=>id===customer?{cash:balance()}:null,
    report:()=>structuredClone({initial:store.purse,balance:balance(),receipts})};
}

// Work from outside, commit a single spokesperson to the appeal. If the
// party stays outside, two actual volunteers must perform the rescues.
export function fireResponse(mode,normal,rain){
  assert.ok(['enter','support','outside'].includes(mode));
  let asked=false;
  return v=>{
    const o=v.observation;
    if(rain&&!o.visible.fireOut){
      const weather=v.attempts.find(d=>d.adapterId==='cast:Create or Destroy Water'&&
        d.route==='slot'&&d.rank===3&&d.target==='center');
      if(weather)return weather;
    }
    if(mode!=='enter'&&!asked&&o.actorId==='warlock'){
      const task=v.attempts.find(d=>d.adapterId==='rally'&&d.skill==='Persuasion');
      if(task){asked=true;return task;}
    }
    return mode==='outside'?null:normal(v);
  };
}
