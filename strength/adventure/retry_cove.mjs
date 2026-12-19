import assert from 'node:assert/strict';
import {decide,repeat} from './retry_rules.mjs';

// A single world owns this ledger. Reset only on the next independent job.
let mode,night;
const events=[];
export function startRetry(style,deadline) {
  assert.ok(['usual','short'].includes(style));
  mode=style; night=deadline;
  events.length=0;
}
export function attempts(){return structuredClone(events);}

export function orderFor(v,who,action,place,count,now,available) {
  const target=action==='hide'?'first-scout':'B6-lock';
  const check=v.lastCheck;
  const previous=count?events.findLast(e=>e.target===target && e.who===who):null;
  if (count && (!previous || !check || previous.at!==check.at || check.serial!==previous.sequenceTag ||
      check.action!==action || check.place!==place || check.who!==who)) return 'reassess';
  return decide(previous?{...previous,signal:check.signal}:null,{
    who,action,place,target,mode:action==='hide'?mode:'usual',pressure:action==='hide'?'clear':'live',
    now,next:previous?previous.at+6:now,cost:6,by:night,count,same:v.sameAttempt,changed:false,available,
    renew:action==='unlock' && v.at===place && v.sameAttempt
  });
}
export function issued(view,who,action,place,count,now,choice) {
  assert.ok(['retry','first'].includes(choice));
  events.push({who,action,place,target:action==='hide'?'first-scout':'B6-lock',sequence:count,
    sequenceTag:(view.lastCheck?.serial??0)+1,at:now,choice});
}

export function coverAt(s,who,target,deadline,canTry,act) {
  const clock=()=>Math.max(s.session.now,s.session.nextOwnTurnAt(who));
  const returning=target==='bank';
  return repeat({who,action:'hide',place:returning?'dens/45':'cove',target,
    mode:returning?'usual':mode,pressure:returning?'live':'clear',clock,
    by:Math.min(night,deadline??night),attempt:act,canTry,events});
}
