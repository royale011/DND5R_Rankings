// A witness, NOT a planner. Inputs: personal observations, proposed actions,
// named party members, and public clock. No condition, schedule, resolver,
// RNG, quotes, Actor, or authority audit. Regression controls omit real legs;
// they don't edit positions, skill outcomes, HP, knowledge, or custody.
const choice=(p,id,method,match=()=>true)=>p.view(id).attempts.find(d=>d.adapterId===method&&match(d));
export function take(p,id,method,match){const d=choice(p,id,method,match);if(!d)return false;
  p.wait(p.start(id,d));return true;}
const walk=(p,id,to)=>take(p,id,'walk',d=>d.to===to);
const knows=(p,id)=>p.view(id).observation.facts.some(f=>f.subject==='service-bay'&&f.predicate==='routeKnown'&&f.value===true);

export function shelter(p){const [lead,...others]=p.ids,{reserve,close}=p.view(lead).observation.briefing;
  // Don't start a new survey if the reports and four entries won't fit.
  while(!knows(p,lead)&&p.now()+300+6*(others.length+p.ids.length)<=reserve){if(!take(p,lead,'investigate'))break;}
  for(const id of others)take(p,lead,'report',d=>d.to===id);
  for(const id of p.ids)walk(p,id,'bay');
  p.wait(reserve);
  // Four independent concurrent declarations and genuine recovery events.
  for(const id of p.ids){const d=choice(p,id,'short-rest');if(d)p.start(id,d);}
  p.wait(close);
}
export function reachQuay(p,{leaveBehind=false}={}){
  const [lead,...others]=p.ids;
  for(const id of others){if(leaveBehind&&id===others.at(-1))continue;walk(p,id,'street');walk(p,id,'quay');}
  if(!walk(p,lead,'gallery'))return;
  while(choice(p,lead,'unlatch'))take(p,lead,'unlatch');
  if(!take(p,lead,'lift'))return;
  for(const z of ['bay','street','quay'])walk(p,lead,z);
}
export function deliver(p){const [lead]=p.ids,{possibleBerths}=p.view(lead).observation.briefing;
  for(const berth of possibleBerths){
    if(p.view(lead).observation.visible.at!==berth&&!walk(p,lead,berth))continue;
    take(p,lead,'observe');
    if(take(p,lead,'receipt')&&!p.view(lead).observation.visible.holding)break;
  }
}
export function play(p,{leaveBehind=false,omitHandoff=false}={}){
  shelter(p);if(!p.stopped())reachQuay(p,{leaveBehind});if(!p.stopped()&&!omitHandoff)deliver(p);
  p.wait(p.view(p.ids[0]).observation.briefing.end);
}
