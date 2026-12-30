// The policy gets only one character's briefing, senses, possessions and memory.
import {PCs,doctor,mother,C6,basket,home,danger,hammock,dusk,bays,landing,same} from './breach_geometry.mjs';
const doIt=(op,args={})=>({adapterId:op,...args});
export function chooseBreach(o){
  const {actorId:id,visible:v,now}=o;
  if(!v.awake)return null;
  const own=v.held.includes(hammock), people=v.people;
  if(id===mother){
    if(v.mainReady&&own&&v.requester&&people.includes(v.requester))return doIt('give',{itemId:hammock,to:v.requester});
    return null;
  }
  if(id===doctor){
    if(!v.mainReady||now<dusk)return null;
    if(own&&v.riteWindow&&!v.hasOpened)return doIt('dance',{to:danger});
    if(v.portal&&PCs.every(k=>people.includes(k)&&v.seenBack[k]!==undefined&&v.seenBack[k]<v.round))return doIt('fold',{itemId:hammock});
    return null;
  }
  if(!PCs.includes(id))return null;
  if(v.zone===C6){
    if(now===0&&v.mainReady)return doIt('listen');
    if(now>=6)return doIt('journey',{to:basket});
  }
  if(v.zone===basket){
    if(id==='Bard'&&!own){if(v.mainReady&&v.requester!==id)return doIt('ask-gift');return null;}
    return doIt('journey',{to:home});
  }
  if(v.zone===home&&own&&people.includes(doctor)&&v.mainReady)return doIt('give',{itemId:hammock,to:doctor});
  if(v.zone===home&&v.portal&&!v.visited&&v.movement>=5)return doIt('cross',{itemId:hammock});
  if(v.zone===danger){
    if(v.arrivedRound<v.round&&v.portal&&v.movement>=5)return doIt('cross',{itemId:hammock});
    if(same(v.cell,landing)&&v.movement>=5)return doIt('step',{to:bays[id]});
  }
  if(v.zone===home&&v.visited&&same(v.cell,landing)&&v.movement>=5)return doIt('step',{to:bays[id]});
  if(id==='Fighter'&&v.zone===home&&!v.portal&&v.threat&&v.riteWindow&&v.mainReady)return doIt('screen');
  return null;
}

// One playable ordinary itinerary. A long journey wakes the driver at the
// quoted arrival time; a receipt does not choose the character's next action.
// No audit, other actor's IO, result predicates or future die is consulted.
export function runProtectedTrip({seat,advance,deadline}){
  const once=id=>{const s=seat(id),d=chooseBreach(s.view());return d?s.act(d):null;};
  const road=()=>Math.max(...PCs.map(id=>once(id).due));
  PCs.forEach(once);advance(6);
  const basketArrival=road();advance(basketArrival);once('Bard');once(mother);
  advance(basketArrival+6);advance(road());once('Bard');
  for(let at=dusk;at<dusk+90;at+=6){
    advance(at);
    for(const id of PCs){const first=once(id);if(first?.status==='completion')once(id);}
    once(doctor);
  }
  advance(deadline);
}
