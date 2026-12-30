// Player choices use only the shared pre-heist plan and actual available actions.
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const [dir,body]=process.argv.slice(2);
const load=s=>import(pathToFileURL(resolve(dir,s+'.mjs')));
const {openMuseum}=await load('museum');
const {take}=await load('museum_script');
const {receive}=await load('museum_watch_policy');
function run(p,x){
  const {ids,talents}=p;
  const local=id=>p.view(id).observation.visible;
  const informed=id=>p.view(id).observation.facts.some(f=>f.predicate==='routeKnown'&&f.subject==='service-bay'&&f.value===true);
  const {reserve,close,end}=p.view(ids[0]).observation.briefing;
  const move=(id,to,op='walk')=>take(p,id,op,d=>d.to===to)&&local(id).at===to;
  const tie=id=>createHash('sha256').update(JSON.stringify(['museum/order',x.seed,id])).digest().readUInt32LE();
  const priority=key=>ids.slice().sort((a,b)=>talents[b][key]-talents[a][key]||tie(a)-tie(b));
  const alone=x.plan==='alone',order=alone?[ids[0]]:priority('investigate');
  const scholar=alone?ids[0]:priority('arcana')[0];
  const carrier=alone?ids[0]:priority('sleight')[0];
  const kits=priority('dex').filter(id=>local(id).work.tool);
  const picks=kits.sort((a,b)=>talents[b].dex+2*talents[b].tools-talents[a].dex-2*talents[a].tools);
  const opener=alone?ids[0]:picks[0]??carrier;
  const route={scholar,carrier,opener,finder:null,known:false,helpers:[]};
  const finish=why=>{p.wait(end);return {...route,why}};
  const tell=(id,to,topic)=>id===to?local(id).work[topic==='jade'?'match':topic]:
    take(p,id,'describe-finding',d=>d.to===to&&d.topic===topic);
  function survey(){
    // Each scheduled investigator has an independent reason to survey.
    for(const id of order){
      assert.ok(take(p,id,'investigate'));
      if(informed(id)){route.finder=id;break;}
    }
    if(!route.finder)return false;
    for(const id of ids)if(id!==route.finder)
      assert.ok(take(p,route.finder,'report',d=>d.to===id)&&informed(id));
    return true;
  }
  assert.ok(take(p,scholar,'study-pedestal'));
  const topic=local(scholar).work.lock?'lock':'defense';
  for(const id of new Set([carrier,opener]))assert.ok(tell(scholar,id,topic));
  route.known=local(carrier).work.lock;
  if(!survey()){
    for(const id of ids)assert.ok(move(id,'street','public-visit'));
    return finish('no surveyed route');
  }
  // The displayed stones can be compared openly. Taking one would
  // risk a public incident. The case remains locked until after hours.
  if(x.plan!=='catch'){
    assert.ok(move(scholar,'ore','public-visit')&&take(p,scholar,'compare-stones')&&move(scholar,'gallery','public-visit'));
    for(const id of new Set([carrier,opener]))assert.ok(tell(scholar,id,'jade'));
    assert.ok(local(opener).work.match && local(carrier).work.match);
  }
  for(const id of ids)assert.ok(move(id,'bay'));
  p.wait(reserve);
  for(const id of ids)p.start(id,p.view(id).attempts.find(d=>d.adapterId==='short-rest'));
  p.wait(close);
  const takeStone=(id,action)=>take(p,id,action)&&local(id).holding;
  if(x.plan!=='catch'){
    if(!move(opener,'ore'))return finish('case approach');
    if(local(opener).work.tool){
      while(!local(opener).work.openCase&&!local(opener).challenged&&!p.stopped()&&p.now()<end-6){
        if(!take(p,opener,'pick-jade'))break;
      }
    }
    if(!local(opener).work.openCase){
      if(local(opener).challenged){take(p,opener,'evade',d=>d.to==='bay');return finish('caught at cabinet');}
      if(!take(p,opener,'break-case'))return finish('glass unavailable');
    }
    if(!take(p,opener,'take-jade')||!local(opener).work.jade)return finish('jade not obtained');
    if(!move(opener,'bay'))return finish('bay return');
    if(opener!==carrier){
      if(!take(p,opener,'pass-jade',d=>d.to===carrier)||!local(carrier).work.jade)return finish('jade not received');
    }
  }
  if(!move(carrier,'gallery'))return finish('gallery');
  if(x.plan==='catch'){
    while(!local(carrier).caseOpen&&!p.stopped()&&!local(carrier).challenged&&p.now()+60<end){
      if(!take(p,carrier,'unlatch'))break;
    }
    if(!takeStone(carrier,'lift'))return finish('catch');
  }else if(!takeStone(carrier,'swap'))return finish('no swap');
  if(local(carrier).barred){
    // The slam is locally observable on both sides. Act in parallel only
    // on the agreed signal. The public lock state, not the die, ends retries.
    while(local(carrier).barred&&!p.stopped()&&!local(carrier).challenged&&p.now()+6<end){
      const actions=[];
      for(const id of alone?[carrier]:ids){
        const v=local(id),item=v.work.tool,actor=talents[id];
        if(!v.barred||v.challenged||!['bay','gallery'].includes(v.at))continue;
        const use=item&&(actor.dex+2*actor.tools>=actor.power);
        if(!use&&actor.power<0)continue;
        const a=p.view(id).attempts.find(d=>use?d.adapterId==='release-bay':d.adapterId==='force-door'&&d.target==='bay');
        if(a){actions.push(p.start(id,a));route.helpers.push([p.now(),id,a.adapterId,v.at]);}
      }
      if(!actions.length)break;
      p.wait(Math.max(...actions));
    }
    if(local(carrier).barred)return finish('barred');
  }
  if(!move(carrier,'bay'))return finish('departure');
  for(const id of ids)if(id!==carrier)move(id,'street');
  if(!move(carrier,'street'))return finish('street');
  for(const id of ids)if(id!==carrier)move(id,'alley');
  receive(p,carrier);
  return finish('reception');
}
for(const q of JSON.parse(body)){
 const h=openMuseum(q),p=h.player;
 const route=run(p,q),r=h.result();
 assert.deepEqual(r.assessment.executionFaults,[]);
 const timeline=r.events.filter(e=>['failure','completion','interrupt'].includes(e.type)).map(e=>[e.at,e.actorId,e.adapterId,e.type]);
 const watch=r.events.filter(e=>e.type==='world'&&['watch-intercept','watch-disturbance','contact-step','source-patrol'].includes(e.adapterId)).map(e=>[e.at,e.adapterId]);
 const info={q,route,at:r.at,timeline,watch,goals:r.goals.parts.map(e=>[e.id,e.value]),final:r.goals.scorable,receipt:r.observedHandoff,holder:r.object.holder,
   error:r.encounter?.status??null,findings:r.findings,alarm:r.alarm,loan:r.loan,
   checked:r.checks.map(e=>[e.at,e.actor,e.method,e.dc,e.roll,e.basis.modifier,e.success]),
   stamp:createHash('sha256').update(JSON.stringify(r.events)).digest('hex'),rankEligible:false};
 console.log(JSON.stringify(info));
}
