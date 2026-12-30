// Extra measurements for the level 23 conditional lanes. Times are seconds.
import assert from 'node:assert/strict';

export function watch(mode) {
  assert.ok(['first', 'gate'].includes(mode));
  const facts = {};
  function note(event, at) {
    assert.ok(['hostile', 'engaged', 'gate'].includes(event) &&
      Number.isSafeInteger(at) && at>=0 && at%6===0);
    facts[event]=Math.min(facts[event]??Infinity,at);
  }
  function read() {
    const start = mode==='first'
      ? Math.min(facts.hostile??Infinity, facts.engaged??Infinity)
      : facts.gate??Infinity;
    return {...facts, start:Number.isFinite(start)?start:null,
            deadline:Number.isFinite(start)?start+30:null};
  }
  return {note,read};
}

// Last known direction is followed up to the bend. A target on the far
// side is selected only after rounding that bend. No new view of 11a.
export function advance(front, goal, narrow, budget=30) {
  assert.ok([front,goal,budget].every(x=>Number.isInteger(x)&&x%5===0&&x>=0));
  let used=0, extra=0, pos=front;
  while(pos<goal) {
    const squeeze=narrow && pos===15;
    const cost=squeeze?10:5;
    if (used+cost>budget) break;
    used+=cost;
    if(squeeze)extra+=5;
    pos+=5;
  }
  return {front:pos, used, extra, from:front};
}

// Front is the leading occupied cell. The trailing row of a Large figure
// is ONE square back. The first 20 feet end at a blind bend.
export function rearGap(front, runner) {
  return Math.max(0,runner-front,front-5-runner);
}
export function intercept({front,approach,narrow,seen,runners}) {
  // No player coordinates past the corner are used in the first decision.
  if (!seen) return null;
  const first=advance(front,20,narrow,30-approach);
  if(first.front<20) return {...first, approach, sight:false};
  const nearest=runners.filter(r=>!r.dead).sort((a,b)=>a.place-b.place)[0];
  if(!nearest) return {...first,approach,sight:true};
  // Adjacent unoccupied cell on this side, otherwise stop at reach.
  const next=advance(first.front,Math.max(first.front,nearest.place-5),false,30-approach-first.used);
  const reach=Math.max(5,nearest.place-next.front);
  return {...first,approach,front:next.front,used:first.used+next.used,sight:true,
    reach,seenAt:nearest.place,id:nearest.id,strike:reach<=10};
}

// The figure on the slab has to stand. A shut panel can be opened
// by a free hand. Its state is observed at the panel, never from 13.
export function pursuit({at,remaining,stood,closed,light}) {
  assert.ok(remaining>=0 && at>=0);
  const allowance=stood?15:30;
  const spent=Math.min(allowance,Math.max(0,remaining-5));
  const opened=closed && at+spent>=10;
  const feet=remaining-spent;
  return {at,spent,allowance,opened,feet,
    sees:light && (!closed||opened) && at+spent>=10 && feet<=30};
}
