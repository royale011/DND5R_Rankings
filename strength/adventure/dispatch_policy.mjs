// A public, authored forecast for the dispatch regression mission. This module
// receives observations and source capabilities only; it cannot read the gate,
// corpse, RNG, quote API or actual scene variant. Predictions are not scores.
import {compileForecast,chooseAction} from './policy.mjs';

const C='Cleric',R='Rogue';
const location=(f,id,to)=>Object.fromEntries(['camp','site','vault'].map(x=>[id+':'+x,x===to]));
const ref='authored:dispatch-public-prior-v1';
export function investigationPrior(own,dc){
  const mod=own.mod.Investigation,floor=own.checkFloor.Investigation;
  if(!Number.isFinite(mod)||!Number.isFinite(floor)||!Number.isFinite(dc))throw new Error('missing source check profile');
  const single=Array.from({length:20},(_,i)=>Number(Math.max(floor,i+1)+mod>=dc)).reduce((a,b)=>a+b)/20;
  return own.advantage.Investigation?1-(1-single)**2:single;
}
export function chooseDispatch({views,catalog,pool,restCompleted,restPermitted,castActive,wordRejected,unanswered=false,prior,deadline,nodeBudget=4000}) {
  const c=views.Cleric.observation,r=views.Rogue.observation;
  const known=(o,p)=>o.facts.some(f=>f.predicate===p);
  const route=catalog.adapters.find(a=>a.effectTags.includes('testimony-from-corpse')&&pool.includes(a.resource));
  if(!route)return {actionId:null,coverageGap:'No implemented lawful information route for this observed mission'};
  const prepared=c.own.state.prepared.includes(route.resource);
  const at={...location(null,C,c.visible.at),...location(null,R,r.visible.at)};
  const facts={...at,Rclue:known(r,'corpseLocation'),Cclue:known(c,'corpseLocation'),
    prepared,restCompleted,castActive,Cword:known(c,'wordInLife'),wordRejected,unanswered,
    open:c.visible.gateOpen===true,hasDispatch:c.own.state.inventory.held.includes('dispatch'),delivered:false};
  const rank=prior.spellLevel,slots=c.own.state.slots;
  const resourceKeys=slots.map((_,i)=>'slot:'+String(i+1));
  const resources=Object.fromEntries(resourceKeys.map((k,i)=>[k,slots[i]]));
  const capacities=Object.fromEntries(resourceKeys.map((k,i)=>[k,c.own.state.maxSlots[i]]));
  const ops=[];
  const add=(id,actor,duration,required,effect,extra={})=>ops.push({id,actor,channel:'exclusive',duration,sourceRef:ref,
    require:{facts:required},outcomes:[{probability:1,effect:{facts:effect}}],...extra});
  add('rogue:site',R,prior.travelSeconds,{[R+':camp']:true,Rclue:false},location(null,R,'site'));
  add('rogue:search',R,prior.searchSeconds,{[R+':site']:true,Rclue:false},{},{
    require:{facts:{[R+':site']:true,Rclue:false},before:Math.max(0,(prior.clueExpiresAt??deadline)-prior.searchSeconds)},
    outcomes:[{probability:prior.clueProbability,effect:{facts:{Rclue:true}}},
      {probability:1-prior.clueProbability,effect:{facts:{}}}].filter(o=>o.probability>0)});
  add('rogue:return',R,prior.travelSeconds,{[R+':site']:true,Rclue:true},location(null,R,'camp'));
  add('rogue:report',R,prior.speechSeconds,{[R+':camp']:true,[C+':camp']:true,Rclue:true,Cclue:false},{Cclue:true});
  if(restPermitted) add('cleric:prepare',C,prior.restSeconds,{[C+':camp']:true,Cclue:true,prepared:false,restCompleted:false},{},
    {outcomes:[{probability:1,effect:{facts:{prepared:true,restCompleted:true},set:capacities}}]});
  add('cleric:site',C,prior.travelSeconds,{[C+':camp']:true,Cclue:true,prepared:true,hasDispatch:false},location(null,C,'site'));
  for(let i=rank-1;i<slots.length;i++) if(capacities[resourceKeys[i]]>0) {
    add('cleric:cast:'+String(i+1),C,prior.actionSeconds,{[C+':site']:true,Cclue:true,prepared:true,castActive:false,Cword:false},{castActive:true},
      {sourceRef:route.sourceRef.sourceId,cost:{['slot:'+String(i+1)]:1}});
  }
  add('cleric:question',C,prior.speechSeconds,{[C+':site']:true,castActive:true,Cword:false,unanswered:false},{Cword:true});
  add('cleric:word',C,prior.speechSeconds,{[C+':site']:true,Cword:true,wordRejected:false,open:false},{},{
    outcomes:[{probability:prior.unchangedWordProbability,effect:{facts:{open:true}}},
      {probability:1-prior.unchangedWordProbability,effect:{facts:{wordRejected:true}}}]});
  add('cleric:vault',C,prior.travelSeconds,{[C+':site']:true,open:true,hasDispatch:false},location(null,C,'vault'));
  add('cleric:take',C,prior.actionSeconds,{[C+':vault']:true,hasDispatch:false},{hasDispatch:true});
  add('cleric:leave',C,prior.travelSeconds,{[C+':vault']:true,hasDispatch:true},location(null,C,'site'));
  add('cleric:return',C,prior.travelSeconds,{[C+':site']:true,hasDispatch:true},location(null,C,'camp'));
  add('cleric:handoff',C,prior.actionSeconds,{[C+':camp']:true,hasDispatch:true},{delivered:true});
  // No true suitability, current password, DC, success roll or future receipt is
  // an input. A later failed check becomes another actual observation and replans.
  const model=compileForecast({capacities,operators:ops,goal:{kind:'all',facts:{delivered:true}},
    progress:{Rclue:.025,Cclue:.05,prepared:.06,castActive:.07,Cword:.08,open:.08,hasDispatch:.1}});
  return {...chooseAction({state:{time:c.now,facts,resources},model,deadline,nodeBudget,horizon:32}),resource:route.resource,
    forecastPrior:prior,scope:'dispatch mission only; source-discovered information route; incomplete forecast search allowed'};
}
