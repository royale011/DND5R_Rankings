// A declaration is based on party knowledge. The referee separately checks
// detection, actual payments, expiry and interruption. Durations are seconds.
import assert from 'node:assert/strict';
const seconds=v=>Number.isSafeInteger(v)&&v>=0;
export function planBeforeContact({
  reason, opportunity, knownDelay, duration, ready, budget, conflicts,
  renewal, maintained, verbal, hiding, signals, hostile, initiative, lastChance
}){
  assert.ok(['none','habit','briefing','observation','warning'].includes(reason));
  assert.ok(['clear','uncertain','contested'].includes(opportunity));
  assert.ok(knownDelay===null||seconds(knownDelay));
  assert.ok(seconds(duration)&&duration>0);
  for(const flag of [ready,budget,conflicts,renewal,maintained,verbal,hiding,signals,hostile,initiative,lastChance])
    assert.equal(typeof flag,'boolean');
  if(initiative||hostile||opportunity==='contested')return 'initiative';
  if(!ready||!budget||conflicts)return 'unavailable';
  if(reason==='none')return 'no-basis';
  if(maintained)return 'keep';
  if(knownDelay!==null&&knownDelay>=duration)return 'too-early';
  // A short-duration spell can still be appropriate at a real breach or signal.
  // "Renewal" means a repeatable routine with affordable, explicit new payments.
  if(knownDelay===null&&!renewal)return 'need-timing';
  if(hiding&&verbal&&!lastChance)return 'keep-hidden';
  if(opportunity==='uncertain'&&signals&&!lastChance)return 'avoid-alert';
  return 'attempt';
}
export function inForce({paid,complete,expires,now,interrupted}){
  assert.ok([paid,interrupted].every(x=>typeof x==='boolean'));
  assert.ok([complete,expires,now].every(seconds)&&expires>=complete);
  return paid&&!interrupted&&complete<=now&&now<expires;
}
// Envelope only. A sound that reaches a creature is not proof of recognition.
export function audibleFeet(noise,dice){
  const step={quiet:5,normal:10,loud:50}[noise];
  assert.ok(Number.isInteger(step)&&dice.length===2&&dice.every(n=>Number.isInteger(n)&&n>=1&&n<=6));
  return (dice[0]+dice[1])*step;
}

export function trailPlan({mode,where,told,guide,able,materials,steel,box,free,active}){
  assert.ok(['initial','ordinary','guide','habit','delayed','steps'].includes(mode));
  assert.ok(['junction','trail-break','threshold'].includes(where));
  const edge=where==='threshold';
  // Escort permission does not itself disclose the interior. 'guide' tests a
  // more informative briefing. A habitual lamp is independent of this chapter.
  const reason=edge?'observation':told||mode==='guide'&&guide?'briefing':mode==='habit'?'habit':'none';
  const input={reason,opportunity:edge?'uncertain':'clear',knownDelay:null,duration:3600,
      ready:able&&steel&&materials&&box,budget:free,conflicts:false,renewal:true,
      maintained:active,verbal:true,hiding:false,signals:true,hostile:false,initiative:false,lastChance:false};
  const decision=where==='trail-break'&&mode==='initial'?'skip-renewal':planBeforeContact(input);
  return {reason,decision};
}
