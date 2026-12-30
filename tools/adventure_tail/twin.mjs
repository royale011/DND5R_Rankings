// The alternate transaction applies solely to the first gate's Dispel Magic.
// No hypothetical version is returned to a controller or a payment authority.
import assert from 'node:assert/strict';

export function project(slots,source,dest) {
  const v=slots.slice();
  assert([3,4].includes(source) && [3,4].includes(dest) && source!==dest);
  assert(v.every(n=>Number.isSafeInteger(n)&&n>=0)&&v[dest-1]>0,'insufficient balance');
  v[source-1]++; v[dest-1]--;
  return v;
}

export function guard(state,source,dest,onMismatch) {
  if(!state || !state.own)return state;
  const old=state.own.state.slots;
  if(old[dest-1]<=0){onMismatch('exhausted');return state;}
  const other=project(old,source,dest);
  const menu=old.some((x,i)=>Boolean(x)!==Boolean(other[i]));
  // A decision may use only the available options and the current actor's
  // observations. Treat a numeric read as material even if today's action
  // will turn out to be the same. A new reader needs separate verification.
  const watched=new Proxy(old,{get(target,field,receiver){
    if([String(source-1),String(dest-1)].includes(field))onMismatch('reserve');
    return Reflect.get(target,field,receiver);
  }});
  const own={...state.own,state:{...state.own.state,slots:watched}};
  return new Proxy({...state,own},{get(target,field,receiver){
    if(field==='attempts' && menu)onMismatch('options');
    return Reflect.get(target,field,receiver);
  }});
}

export function rewrite(events,point,source,dest,revalue) {
  const result=events.slice(),slot=point.actionId,paid=point.id;
  const previous=new Map(),converted=new WeakMap();
  let working=false;
  function snapshot(v){
    if(converted.has(v))return converted.get(v);
    const slots=project(v.state.slots,source,dest);
    assert(slots.every((x,i)=>x<=v.state.maxSlots[i]),'over capacity');
    const state={...v.state,slots};
    const version=revalue(v,state);
    previous.set(v.version,version);
    const alt={...v,state,version};
    converted.set(v,alt);
    return alt;
  }
  function change(v,e){
    if(v.cleric)return {...v,cleric:snapshot(v.cleric)};
    if(e.actorId==='cleric'&&v.state)return snapshot(v);
    return v;
  }
  for(let i=point.first;i<events.length;++i){
    const ev=events[i],e={...ev};
    if(e.actionId===slot){
      assert(e.adapterId==='cast-dispel-magic'&&e.actorId==='cleric');
      const p=e.payment;
      assert(e.declaration.rank===source&&p.cost.rank===source&&
             p.cost.slotRank===source&&p.claim.rank===source&&p.claim.route==='slot');
      assert.equal(p.path,JSON.stringify([p.claim.grantId,'slot',source]));
      e.declaration={...e.declaration,rank:dest};
      e.payment={...p,claim:{...p.claim,rank:dest},cost:{...p.cost,rank:dest,slotRank:dest},
                 path:JSON.stringify([p.claim.grantId,'slot',dest])};
    }
    // The begin record repeats the pre-payment snapshot even though
    // the payment line has already been emitted. Never charge it twice.
    if(working && e.before){
      if(e.actionId===slot&&e.type==='begin')assert.deepEqual(e.before,point.before);
      else e.before=change(e.before,e);
    }
    if(e.id===paid)working=true;
    if(working && e.after)e.after=change(e.after,e);
    if(e.actorId==='cleric' && e.actionId!==slot){
      for(const name of ['quotedVersion','expectedVersion']){
        if(e[name]!=null){assert(previous.has(e[name]),'unverified subsequent reference'); e[name]=previous.get(e[name]);}
      }
    }
    result[i]=e;
  }
  assert(working&&previous.size>0);
  return result;
}
