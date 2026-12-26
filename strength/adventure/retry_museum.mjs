// A player may stop searching without being told which clue was missed.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {bind} from './retry_days.mjs';
import {decide} from './retry_rules.mjs';
import {createHash} from 'node:crypto';
const [dir,spec]=process.argv.slice(2);
const load=name=>import(pathToFileURL(resolve(dir,name+'.mjs')));
const {openMuseum}=await load('museum');
const {take}=await load('museum_script');
const {receive}=await load('museum_watch_policy');
const inspect=bind('1C','handoff','investigate');
const latch=bind('1C','handoff','unlatch');
const vent=bind('1C','escape','climb-vent');

function play(p,mode,search,path){
  const [lead,...others]=p.ids;
  const {reserve,close,end}=p.view(lead).observation.briefing;
  const facts=id=>p.view(id).observation;
  const at=id=>facts(id).visible.at;
  const knows=id=>facts(id).facts.some(f=>f.subject==='service-bay'&&f.predicate==='routeKnown'&&f.value===true);
  const walk=(id,to)=>take(p,id,'walk',q=>q.to===to);
  const evidence=[];
  function series(next,action,target,who,duration,by,ok,pressure,feedback){
    const place=at(who);
    let last=null, count=0;
    for(;;){
      const now=p.now();
      const local=facts(who).visible;
      const choice=next(last,{who,action,target,place,count,now,next:now,cost:duration,by,freshChannel:!!last&&last.at<=now,
        same:at(who)===place,mode,pressure,changed:local.challenged||local.detained||p.stopped(),
        available:p.view(who).attempts.some(a=>a.adapterId===action),renew:pressure==='live'&&!local.challenged});
      if(!['first','retry'].includes(choice))return choice;
      assert.ok(take(p,who,action));
      const done=p.now();
      const result=done!==now+duration?'interrupted':ok()?'success':feedback?'failure':'undisclosed';
      last={who,action,target,place,sequence:++count,signal:result,at:done};
      evidence.push({...last,start:now,choice});
      if(result!=='failure')return result;
    }
  }
  // Three explicit preparations: no clue, a scheduled independent survey by
  // each party member, or prior confirmation of a specific access point.
  const scouts=search==='team'?p.ids:[lead];
  let finder=null;
  for(const id of scouts){
    const aware=search==='informed';
    const seen=series(aware?decide:inspect,'investigate','service',id,300,
        reserve-6*(p.ids.length+others.length),()=>knows(id),'clear',aware);
    if(seen==='success'){finder=id;break;}
  }
  function ready(state){return {finder,state,evidence};}
  if(!finder)return ready('no-route-yet');
  for(const id of p.ids)if(id!==finder)assert.ok(take(p,finder,'report',d=>d.to===id)&&knows(id));
  for(const id of p.ids)assert.ok(walk(id,'bay'));
  p.wait(reserve);
  for(const id of p.ids){
    const rest=p.view(id).attempts.find(d=>d.adapterId==='short-rest');
    assert.ok(rest);p.start(id,rest);
  }
  p.wait(close);
  for(const id of others)walk(id,'street');
  if(!walk(lead,'gallery'))return ready('approach');
  if(path==='latch'){
    const stage=series(latch,'unlatch','project-catch',lead,60,end-1,()=>facts(lead).visible.caseOpen===true,'clear',true);
    if(stage!=='success')return ready(stage);
    if(!take(p,lead,'lift'))return ready('no-pickup');
    walk(lead,'bay');walk(lead,'street');
  }else{
    assert.ok(take(p,lead,'snatch'));
    const stage=series(vent,'climb-vent','V12',lead,6,end-1,()=>at(lead)==='predators','live',true);
    if(stage!=='success')return ready(stage);
    // Leave the chase open when the guard is present. A new search under
    // pursuit needs a fresh observation, not an assumed hidden failure.
    return ready('vent-crossed');
  }
  if(at(lead)==='street'&&facts(lead).visible.holding){
    for(const id of others)walk(id,'alley');
    receive(p,lead);
  }
  p.wait(end);
  return ready('followed');
}

for(const input of JSON.parse(spec)){
  const h=openMuseum({seed:input.seed,condition:'gala'});
  const log=play(h.player,input.mode,input.search,input.path);
  const r=h.result();
  assert.ok(!r.ranking_eligible && !r.assessment.executionFaults.length);
  const steps=r.events.filter(e=>['failure','completion'].includes(e.type)&&['investigate','climb-vent','unlatch','receipt','report','lift','snatch'].includes(e.adapterId))
    .map(e=>[e.at,e.actorId,e.adapterId,e.startedAt,e.actionId,e.type]);
  for(const x of log.evidence)if(x.signal!=='interrupted')assert.ok(steps.some(([at,id,name])=>at===x.at&&id===x.who&&name===x.action));
  const row={...input,...log,steps,at:r.at,alarm:r.alarm,held:r.object.holder,received:r.observedHandoff,
    checks:r.checks.map(e=>[e.at,e.actor,e.method,e.dc,e.roll,e.basis.modifier,e.success]),
    contacts:r.events.filter(e=>e.type==='world'&&['guard-step','watch-intercept','contact-step'].includes(e.adapterId)).map(e=>[e.at,e.adapterId]),
    stamp:createHash('sha256').update(JSON.stringify(r.events)).digest('hex'),rankEligible:false};
  console.log(JSON.stringify(row));
}
