// Fire needs, observations and costs. The actor gets no decision horizon.
import assert from 'node:assert/strict';
import {assign} from './horizon_policy.mjs';
export function firePlan(habit,formation,normal){
  assert.ok(['save','now','wait'].includes(habit));
  assert.ok(['split','enter','support','outside'].includes(formation));
  const limit={save:Infinity,now:0,wait:2}[habit];
  const turns=new Set();
  let called=false;
  return v=>{
    const {actorId:id,visible:o}=v.observation;
    const offer=(kind,p)=>v.attempts.find(d=>d.adapterId===kind&&p(d));
    if(formation!=='enter'&&id==='warlock'&&!called){
      const d=offer('rally',x=>x.skill==='Persuasion');
      if(d){called=true;return d;}
    }
    if(id==='cleric'&&o.at==='fire-safe'&&o.turn){
      turns.add(o.turn.id);
      // Wait for visible progress at the front of the hall. No claims about
      // whether an unseen Influence check passed or when the NPCs will act.
      const progress=o.coveDay.waterWork.some(t=>t.delivered>0);
      if(turns.size>limit&&!o.fireOut&&(habit==='now'||!progress)){
        const d=offer('cast:Create or Destroy Water',x=>
          x.route==='slot'&&x.rank===3&&x.target==='center');
        if(d)return d;
      }
    }
    return (formation==='outside'||formation==='split'&&['cleric','warlock'].includes(id))?
      null:normal(v);
  };
}

// Public episode receipt. A bound limits computation only; it never authorizes
// marking someone dead, removing an injury, resting or advancing the quest.
export function evacuation(who,roster,positions){
  const rescued=[],lost=[],unresolved=[];
  const point=id=>positions(id);
  for(const n of who){
    if(n.dead)lost.push(n.id);
    else if(point(n.id)==='fire-safe'&&n.hp>0)rescued.push(n.id);
    else unresolved.push(n.id);
  }
  const delayed=roster.filter(id=>!['sea','fire-safe'].includes(point(id)));
  return {rescued,lost,unresolved,delayed};
}

// Only ask someone to pay after the group has heard the offers. A return
// target must be the camp the caster actually stood in. A second attempt
// cannot use the original forecast in lieu of a current, payable quote.
export function retrieve(s,{at,action,when,turn,path,owns,pending,scout,intent,caster}){
  for(const id of ['wizard','warlock']){
    if(!action(id,'offer-return-plan')&&!pending())return false;
  }
  const cards=s.view(scout).observation.visible.coveDay.plans;
  const offers=cards.filter(x=>x.zone==='cove'&&(caster==='available'||x.id===caster)).map(x=>x.offer);
  const selected=assign(intent,offers);
  if(!selected)return false;
  const id=selected.id;
  if(at(id)!=='cove'||at(scout)!=='cove'||!s.view(id).observation.visible.coveDay.survey)return false;
  function jump(to,rank){
    const here=at(id);
    if(at(scout)!==here||!action(scout,'offer-passage',d=>d.to===id))return false;
    return turn(id,when('cast:Dimension Door',d=>d.companion===scout&&d.to===to&&d.rank===rank))&&
      at(scout)===to&&at(id)===to;
  }
  if(!jump('B13-entry',selected.pay[0]))return false;
  turn(scout,when('hide',d=>d.channel==='bonus'));
  if(!path(scout,'B13-cover','B13-hoard'))return false;
  turn(scout,when('take',d=>d.item==='B13-gem'&&d.channel==='free'));
  if(!path(scout,'B13-cover','B13-entry')||!jump('cove',selected.pay[1]))return false;
  return owns(scout,'B13-gem');
}
