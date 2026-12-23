// A guide at camp can describe local terrain, never the enemy's choice of road.
// The referee checks the conversation. Only the answer is passed to the player.
import assert from 'node:assert/strict';
import {distance} from './steading_geometry.mjs';

export function conversation(context, roster, guide, hears) {
  const {map,asked,familiar,sameLanguage}=context;
  for(const value of [map,asked,familiar,sameLanguage])assert.equal(typeof value,'boolean');
  const speaker=roster.find(a=>a.id==='cleric');
  const ready=a=>a && !a.actor.dead && a.actor.hp>0 && !a.actor.incapacitated && !a.sleep;
  const channel=(a,b)=>ready(a)&&ready(b)&&a.area==='camp'&&b.area==='camp'&&
    distance(a.xy,b.xy)<=30 && hears(a,b);
  const heard=!!(asked && channel(speaker,guide));
  const reply=heard && sameLanguage && familiar;
  const reports=roster.map(a=>({
    id:a.id,
    source:map?'map':reply&&channel(guide,a)?'guide':null
  }));
  return {speaker:speaker.id,heard,reply,recipients:reports,
          feet:guide?distance(speaker.xy,guide.xy):null};
}

export function camp(context,npc,stock,s) {
  // Six seconds to ask a short question and point out a turning on a map,
  // within an existing gap after equipment is ready. No change to enemy clocks.
  const {pcs,byId,silenceAt}=npc;
  const guide=byId.get('camp-guide-01');
  const channel=(a,b)=>!silenceAt(a.xy)&&!silenceAt(b.xy)&&
    (a!==guide ? stock.inventory.forActor(a.id).read().canSpeak : true);
  const start=s.now;
  assert.equal(start,3624);
  const question=conversation(context,pcs,guide,channel);
  if(context.asked)s.advanceTo(start+6);
  const finish=conversation(context,pcs,guide,channel);
  assert.deepEqual(finish,question);
  const delivery={...finish,asked:context.asked,at:start,completed:s.now};
  return {
    record:delivery,
    knows:id=>delivery.recipients.some(e=>e.id===id&&e.source!==null)
  };
}

export function brief({map,ask,local,shared=true}){
  return {map,asked:ask,familiar:local,sameLanguage:shared};
}

export function doctrine(plan,known,v){
  if(!known || !v.own.able || !['warlock','rogue'].includes(v.id))return false;
  if(plan==='posts')return v.at===3630;
  return plan==='rotate'&&v.at===4530&&v.knowledge.haltedForces.includes('force1')&&
    !v.foes.some(f=>f.visible&&f.aliveObserved&&!f.stuporObserved);
}
