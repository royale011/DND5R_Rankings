// Witnesses, not a planner. Only personal menus/observations, known companions
// and the public clock, never a resolver, condition, future die or world audit.
const choice=(p,id,method,match=()=>true)=>p.view(id).attempts.find(d=>d.adapterId===method&&match(d));
export function take(p,id,method,match){const d=choice(p,id,method,match);if(!d)return false;
  p.wait(p.start(id,d));return true;}
const walk=(p,id,to)=>take(p,id,'walk',d=>d.to===to);
const visible=(p,id)=>p.view(id).observation.visible;
const knows=(p,id)=>p.view(id).observation.facts.some(f=>f.subject==='service-bay'&&f.predicate==='routeKnown'&&f.value===true);

export function shelter(p){const [lead,...others]=p.ids,{reserve,close}=p.view(lead).observation.briefing;
  while(!knows(p,lead)&&p.now()+300+6*(others.length+p.ids.length)<=reserve){if(!take(p,lead,'investigate'))break;}
  for(const id of others)take(p,lead,'report',d=>d.to===id);
  for(const id of p.ids)walk(p,id,'bay');
  p.wait(reserve);
  for(const id of p.ids){const d=choice(p,id,'short-rest');if(d)p.start(id,d);}
  p.wait(close);
}
function outCompanions(p,leaveBehind){for(const id of p.ids.slice(1)){
  if(leaveBehind&&id===p.ids.at(-1))continue;walk(p,id,'street');walk(p,id,'quay');}}
export function reachQuay(p,{leaveBehind=false}={}){
  const [lead]=p.ids;outCompanions(p,leaveBehind);
  if(!walk(p,lead,'gallery'))return;
  while(choice(p,lead,'unlatch'))take(p,lead,'unlatch');
  if(!take(p,lead,'lift'))return;
  for(const z of ['bay','street','quay'])walk(p,lead,z);
}
export function deliver(p,id=p.ids[0]){const {possibleBerths}=p.view(id).observation.briefing;
  for(const berth of possibleBerths){
    if(visible(p,id).at!==berth&&!walk(p,id,berth))continue;
    take(p,id,'observe');if(take(p,id,'receipt')&&!visible(p,id).holding)break;
  }
}
export function extraction(p,route){const [id]=p.ids;
  if(route==='swap'){
    walk(p,id,'ore');take(p,id,'observe');take(p,id,'break-case');take(p,id,'take-jade');
    if(!take(p,id,'evade',d=>d.to==='bay'))walk(p,id,'bay');
  }
  if(!walk(p,id,'gallery'))return;
  if(!take(p,id,route==='swap'?'swap':'snatch'))return;
  if(route==='window'){
    take(p,id,'break-window');take(p,id,'jump-window');take(p,id,'stand');
  }else if(visible(p,id).barred){
    while(visible(p,id).at==='gallery'&&take(p,id,'climb-vent')){}
    // Search the local wall, not the judge's map. No destination declaration
    // until this person has a paid observation. Each crossing is individual.
    while(visible(p,id).at==='predators'&&!choice(p,id,'walk')&&take(p,id,'investigate')){}
    for(const zone of ['predators','fossils'])while(visible(p,id).at===zone&&take(p,id,'walk')){}
    if(visible(p,id).at==='ore')walk(p,id,'bay');
  }else walk(p,id,'bay');
  if(visible(p,id).at!=='street')walk(p,id,'street');walk(p,id,'quay');
}
export function play(p,{leaveBehind=false,omitHandoff=false,route='quiet'}={}){
  if(!['quiet','swap','vent','window'].includes(route))throw Error('unknown museum route');
  shelter(p);
  if(!p.stopped()){
    if(route==='quiet')reachQuay(p,{leaveBehind});else{outCompanions(p,leaveBehind);extraction(p,route);}
  }
  if(!p.stopped()&&!omitHandoff)deliver(p);
  p.wait(p.view(p.ids[0]).observation.briefing.end);
}
