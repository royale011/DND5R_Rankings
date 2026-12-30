// One attempt at a time. This module can choose an offer, never award its result.
import assert from 'node:assert/strict';

function stamp(t) {
  assert.ok(Number.isSafeInteger(t) && t >= 0);
  return t;
}

export function decide(last, view) {
  const {who, action, place, target, now, next, cost, mode, pressure, count} = view;
  for (const v of [who,action,place,target]) assert.ok(typeof v === 'string' && v.length);
  assert.ok(['usual','short'].includes(mode));
  assert.ok(['clear','live','lost','uncertain'].includes(pressure));
  stamp(now); stamp(next); stamp(cost); stamp(count);
  assert.ok(cost > 0);
  if (count) {
    if (!last || last.who!==who || last.action!==action || last.place!==place ||
        last.target!==target || last.sequence!==count || last.at>now || view.same!==true)
      return 'reassess';
    stamp(last.at);
    if (last.signal==='success') return 'complete';
    if (last.signal!=='failure') return 'unknown';
  } else assert.equal(last,null);
  if (pressure==='lost') return 'lost';
  if (pressure==='uncertain') return 'reassess';
  if (view.changed!==false) return 'reassess';
  if (view.available!==true) return 'unavailable';
  if (count && view.reopenAt!=null && now<stamp(view.reopenAt)) return 'cooldown';
  if (view.possible===false) return 'change-method';
  if (now<next) return 'wait';
  if (last && last.at===now && view.freshChannel!==true) return 'wait';
  // The caller supplies the last admissible completion, including any reserve.
  // A policy limit is not a deadline, and a deadline is not a failure.
  if (view.by!=null && now+cost>stamp(view.by)) return 'out-of-time';
  if (count && pressure==='live' && view.renew!==true) return 'reassess';
  if (mode==='short' && count>=2) return 'leave';
  return count?'retry':'first';
}

// Skip narration only. Every paid attempt still runs in the original session.
// Gate only on personal feedback from the immediately preceding action.
export function repeat({who,action,place,target,mode,pressure,clock,by,attempt,canTry,events}) {
  let last=null,count=0;
  for (;;) {
    const now=stamp(clock());
    const choice=decide(last,{who,action,place,target,mode,pressure,count,now,next:last?last.at+6:now,
      cost:6,by,same:true,changed:false,available:canTry(),renew:pressure==='live'});
    if (!['first','retry'].includes(choice)) return choice;
    const done=attempt();
    assert.ok(done && done.at===now && done.token && ['success','failure','undisclosed'].includes(done.signal));
    last=Object.freeze({who,action,place,target,sequence:++count,at:now,signal:done.signal});
    events.push({...last,token:done.token,choice});
    if (done.signal==='success') return 'complete';
    if (done.signal!=='failure') return 'unknown';
    assert.ok(clock()>now,'missing turn cost');
  }
}
