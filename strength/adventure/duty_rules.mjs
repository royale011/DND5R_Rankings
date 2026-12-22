// Decisions use the observer's evidence through now, never the actual state
// of the remote post. An accepted assignment alone is not an observation.
import assert from 'node:assert/strict';

const instant=t=>Number.isSafeInteger(t)&&t>=0;
const named=s=>typeof s==='string'&&s.length>0;
export function basis({now,observer,assignment,signals=[],receipts=[],cancelledAt=null}){
  assert.ok(instant(now)&&named(observer));
  const a=assignment;
  if(!a||a.observer!==observer||!named(a.id)||!named(a.post)||!instant(a.issued)||a.issued>now)
    return null;
  if(instant(cancelledAt)&&cancelledAt<=now)return null;
  const token={id:a.id,post:a.post,observer,at:now,kind:a.kind};
  if(a.kind==='signal'||a.kind==='order'){
    const e=signals.find(e=>e.to===observer&&e.post===a.post&&e.kind===a.kind&&
      e.actionable===true&&instant(e.at)&&e.at>=a.issued&&e.at<=now);
    return e?{...token,since:e.at}:null;
  }
  if(!instant(a.due)||a.due<a.issued||now<a.due)return null;
  if(a.kind==='handover')return {...token,since:a.due};
  if(a.kind!=='missing'||!named(a.expected)||a.expected===observer||!instant(a.grace))return null;
  const deadline=a.due+a.grace;
  if(now<deadline||!instant(deadline))return null;
  const received=receipts.some(t=>t.id===a.id&&t.from===a.expected&&t.to===observer&&
      t.post===a.post&&instant(t.at)&&a.issued<=t.at&&t.at<=now);
  return received?null:{...token,since:deadline,expected:a.expected};
}

export function canGo(reason,{actor,alive,here,from,free,route,now}){
  return Boolean(reason&&reason.observer===actor&&reason.at===now&&alive&&free&&
    named(here)&&here===from&&route===true);
}

export function accept({visible,confirmed,reported,firstAt,at}){
  if(!visible||!confirmed||!reported||!instant(at))return {status:'unconfirmed',firstAt};
  if(instant(firstAt)&&firstAt<=at)return {status:'already-warned',firstAt};
  return {status:'new-warning',firstAt:at};
}

// The two comparison orders are fixed before the journey. The same dates
// apply even if the party was still in town at the first watch.
export function changes(start,period,end){
  assert.ok(instant(start)&&instant(period)&&period>0&&instant(end));
  const dates=[];
  for(let t=start;t<end;t+=period)dates.push(t);
  return dates;
}

export const dutyOrder=(at,kind,id,observer,post,expected=null,grace=0,issued=0)=>
  Object.freeze({id,kind,issued,observer,post,expected,due:at,grace});
