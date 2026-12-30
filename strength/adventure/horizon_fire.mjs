// Observe only the first minute of the rescue scene. Stop the record before
// any end-of-window damage. No extension to a second scene or a full-day score.
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const [dir,request]=process.argv.slice(2);
const moduleOf=name=>import(pathToFileURL(resolve(dir,name+'.mjs')));
const {openStormCove}=await moduleOf('storm_cove');
const {fireResponse}=await moduleOf('horizon_policy');
const {rescuePolicy}=await moduleOf('storm_policy');
const people=['pinned','unconscious','kitchen'];
const rain='cast:Create or Destroy Water';
function trial({seed,team,cast}){
  assert.ok(['enter','outside','split','support'].includes(team)&&typeof cast==='boolean');
  const s=openStormCove({seed,prepareWater:true,collapseRound:10});
  const attack=fireResponse(team==='split'?'outside':team,rescuePolicy,cast);
  const r=s.runFire({policy:v=>team==='split'&&['wizard','rogue'].includes(v.observation.actorId)?
    rescuePolicy(v):attack(v)});
  const cut=r.fireAt+60;
  assert.equal(r.at,cut);
  const events=s.session.audit().filter(e=>e.at>=r.fireAt&&e.at<cut);
  const times=id=>events.filter(e=>e.type==='completion'&&e.adapterId===id);
  const arrivals=people.map(id=>{
    const e=events.find(e=>e.type==='completion'&&e.changes.some(c=>c.id===id&&c.from!=='fire-safe'&&c.at==='fire-safe'));
    if(!e)return null;
    assert.ok(!e.after[id].state.dead&&e.effects.some(x=>x.kind==='transfer'&&x.to==='fire-safe'&&x.ids.includes(id)));
    return e.at-r.fireAt;
  });
  const water=times(rain);
  assert.equal(water.length,Number(cast));
  if(cast){
    const [e]=water;
    assert.ok(e.payment.paid&&e.payment.cost.slotRank===3&&e.actorId==='cleric'&&
      e.before.cleric.state.prepared.includes('Create or Destroy Water'));
    assert.ok(e.effects.some(x=>x.field==='fire'&&x.subject==='tavern'&&x.value==='doused'));
    assert.ok(e.at-r.fireAt<6);
  }
  const buckets=[],loaded=new Set();
  for(const e of times('bucket')){
    const {method,item}=e.declaration;
    assert.ok(item===e.actorId+'-pail'&&['bucket-1','bucket-2'].includes(e.actorId));
    if(method==='fill'){
      assert.ok(!loaded.has(item));
      loaded.add(item);
    }else{
      assert.ok(method==='throw'&&loaded.delete(item));
      assert.ok(e.information.some(i=>i.cubicFeet===0.5));
      buckets.push(e.at-r.fireAt);
    }
  }
  const clerk=s.party.actors.find(a=>a.id==='cleric').actor;
  assert.equal(clerk.p.slots[2]-clerk.slots[2],Number(cast));
  assert.deepEqual(s.session.assessment().executionFaults,[]);
  const party=['cleric','rogue','warlock','wizard'];
  const entered={};
  for(const e of times('move')){
    for(const c of e.changes){
      if(c.from==='fire-safe'&&c.at==='doorstep'&&(party.includes(c.id)||c.id.startsWith('rescuer-'))){
        if(c.id.startsWith('rescuer-')){
          assert.ok(times('rally').concat(water).some(a=>a.at<=e.at),'volunteer started before public signal');
        }
        entered[c.id]??=e.at-r.fireAt;
      }
    }
  }
  const pcs=party.filter(id=>Object.hasOwn(entered,id));
  if(team==='outside')assert.deepEqual(pcs,[]);
  if(team==='split')assert.ok(pcs.every(id=>['wizard','rogue'].includes(id)));
  const starts=events.filter(x=>x.type==='start');
  const attempts=times('rescue').map(e=>[e.actorId,e.declaration.target,e.at-r.fireAt]);
  if(team==='outside')assert.ok(attempts.every(a=>a[0].startsWith('rescuer-')));
  return {seed,team,cast,arrivals,buckets,attempts,entered,water:water.length?water[0].at-r.fireAt:null,
    rally:times('rally').map(e=>[e.actorId,e.at-r.fireAt]),
    prefix:createHash('sha256').update(JSON.stringify(starts.filter(e=>e.at<r.fireAt+18)
      .map(e=>[e.at,e.actorId,e.declaration]))).digest('hex'),rankEligible:false};
}
for(const job of JSON.parse(request))console.log(JSON.stringify(trial(job)));
