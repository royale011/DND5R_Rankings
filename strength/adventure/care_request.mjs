// Deliberately separate the requester's knowledge from the referee's inventory.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';

export function askForCare(view) {
  const keys=['audience','sharedLanguage','activeDeal','able','knownAid','available','asked'];
  assert.deepEqual(Object.keys(view).sort(),keys.sort());
  if(!view.audience||!view.sharedLanguage||!view.activeDeal||!view.able||view.asked||view.available)return null;
  return view.knownAid==='shown'?'named':'care';
}
export function answerCare({request,terms,stock,consent,seed,by,bonus}){
  assert.ok(['care','named'].includes(request));
  assert.ok(['decline','show','local','hostile','indifferent','offer'].includes(consent));
  if(terms!=='continue'||!stock||consent==='decline')return {reply:'no',dice:[]};
  if(consent==='show')return {reply:'shown',dice:[]};
  if(consent==='local')return {reply:'treat-here',dice:[]};
  if(consent==='offer')return {reply:'take',dice:[]};
  const dice=Array.from({length:consent==='hostile'?2:1},(_,i)=>face(seed,20,'den-aid','petition',by,i));
  const total=Math.min(...dice)+bonus;
  return {reply:total>=15?'take':'no',dice,bonus,total,dc:15};
}
export function chooseBearer(line,seat){
  assert.ok(line.length&&new Set(line).size===line.length&&['second','front','last'].includes(seat));
  return seat==='front'?line[0]:seat==='last'?line.at(-1):line[Math.min(1,line.length-1)];
}
export function resumeWithAid({word,missing,spell,held}){
  return word!=='hold'&&(!missing||spell||held);
}
export function dose(seed){
  return [0,1].map(i=>face(seed,4,'den-aid','sole-dose',i));
}
export function choosePatient({carrier,bonus,hands,used,reach,ownHP,maxHP,policy}){
  if(used||!bonus||!hands||policy==='keep')return null;
  const dying=reach.find(p=>p.known&&p.distance<=5&&p.down&&!p.dead&&!p.stable);
  const stable=reach.find(p=>p.known&&p.distance<=5&&p.down&&!p.dead);
  if(dying||stable)return (dying||stable).who;
  return policy==='early'&&2*ownHP<=maxHP?carrier:null;
}
