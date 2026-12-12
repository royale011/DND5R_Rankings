import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [dir,...picks]=process.argv.slice(2), load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const [{openParty},{fieldDesk,openFieldDiagnostic},{Dice},{AdventureSession},info,{createCastingInventory},{result}]=await Promise.all([
  ...['party_source','field_bridge','native','session_core','information','casting_inventory'].map(load),
  import(pathToFileURL(`${dir}/runtime/standard/tier-adventure-days/field-trial/jobs.mjs`))]);
const ids=['scout','medic','singer','guide','reader','ranger'];
function setup({seed=41,dc=17,range=5,visible=true}={}){
  let session,party;const clock=()=>session?.now??0,dice=new Dice(seed),ref='fixture:field-station';
  const inv=createCastingInventory({actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:ref})),
    items:[{id:'red',kind:'plain',holder:'medic',uid:'Potion of Healing|XDMG',quantityUnit:'vial',quantity:1,held:true,sourceRef:ref}],
    clock,locate:()=> 'station',withinReach:()=>true,accepts:()=>true});
  const state={visible,range,dc,reads:0,signal:false};
  party=openParty({members:picks.map((pick,i)=>({pick,id:ids[i],inventory:inv.forActor(ids[i]),lastLongRestFinished:null})),clock,dice,
    createInformationState:info.createInformationState,bindInformation:s=>info.createInformationResolver({state:s,
      opportunities:[{id:'look',method:'observe',label:'Read the public board'}],adapters:{now:clock,
        quote:()=>({ok:true,token:{}}),pay:()=>({ok:true,costs:[]}),time:(_,charge)=>({status:charge('board')?'completed':'denied'}),
        geometry:()=>({ok:true,scope:'board',senses:['sight']}),perceive:()=>({observations:state.signal?
          [{subject:'board',predicate:'arcaneSurveyRequested',value:true,sense:'sight'}]:[]})}})});
  const members=Object.fromEntries(party.actors.map(m=>[m.id,m]));
  const desk=fieldDesk({party,dice,sense:id=>{state.reads++;return {people:[{id:'scout',visible:state.visible,clear:true,feet:state.range,
    wounded:members.scout.actor.hp<members.scout.actor.p.hp,willing:true,secret:'receiver-secret'}],
    work:[{visible:state.visible,ref:'scrapings',skill:'Perception',dc:state.dc,secret:'hidden site'}]};},
    difficulty:()=>state.dc});
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'station'})),
    sourceSnapshot:party.sourceSnapshot,zones:[{id:'station',sourceRef:ref}],knowledgeView:()=>[],geometry:{sense:()=>({})},adapters:[desk.adapter]});
  inv.bindSession(session);desk.attach(session);
  const duty=(id,job,branch=0,locked=false)=>result(desk.freeze(id),{job,branch,locked});
  const rest=(id,kind)=>{party.rests.begin(id,kind);session.advanceTo(clock()+(kind==='long'?28800:3600));
    return party.rests.apply(party.rests.finish(id).recovery).event;};
  return {desk,party,session,members,state,inv,duty,rest,clock};
}
const x=setup(), y=setup({seed:99,dc:1,visible:false,range:100});
const {medic,scout,singer,reader,ranger}=x.members;
assert.deepEqual(x.desk.preparation('medic'),y.desk.preparation('medic'));
assert.throws(()=>result({}, {job:1,branch:1}),/freeze/);
assert.throws(()=>fieldDesk({party:{...x.party}}),/enrolled/);
// Role-scoped actual ledger: seeing a request is not telling a colleague.
x.state.signal=true;
assert.equal(x.party.information.resolve({actor:'medic',opportunity:'look'}).status,'resolved');
assert.equal(x.desk.preparation('medic').facts.length,1);
assert.deepEqual(x.desk.preparation('singer').facts,[]);
assert.equal(x.state.reads+y.state.reads,0);
const coord=new Set();
for(const [id,level,tier] of [['scout',3,1],['medic',5,2],['singer',11,3],['guide',17,4]]){
  const m=x.members[id],before=m.io.snapshot();
  for(let job=0;job<17;job++)for(let branch=0;branch<2;branch++){
    const token=x.desk.freeze(id),f=result(token,{job,branch});
    assert.throws(()=>result(token,{job,branch}),/freeze/);
    assert.throws(()=>x.desk.freeze(id),/assigned/);
    const v=f.control.view();assert(!JSON.stringify(v).match(/receiver-secret|hidden site|"dc"|"tier"|"branch"|"job"|profileRef|expectedVersion|seed/i));
    const r=f.finish();assert.deepEqual([r.cell.job,r.cell.branch,r.cell.level,r.cell.tier],[job,branch,level,tier]);
    coord.add(r.projectRef);assert.equal(r.rankEligible,false);assert.equal(r.score,null);assert.equal(r.mode,'continuous');
    assert.throws(()=>f.control.view(),/closed/);
  }
  assert.deepEqual(m.io.snapshot(),before);
}
assert.equal(coord.size,136);console.log('136 Cold job/branch/tier dispatches; no preparation, recovery or payment as a side effect');
const stale=x.desk.freeze('medic');x.session.advanceTo(1);assert.throws(()=>result(stale,{job:1,branch:0}),/stale/);
const initial=medic.access().ordinaryPrepared;
const short=x.rest('medic','short');assert.throws(()=>x.desk.freeze('medic',{event:{...short}}),/genuine/);
assert.throws(()=>x.desk.freeze('singer',{event:short}),/genuine/);
const keep=result(x.desk.freeze('medic',{event:short,choose:()=>assert.fail('no cleric short rest swap')}),{job:16,branch:1});keep.finish();
assert.deepEqual(medic.access().ordinaryPrepared,initial);
const long=x.rest('medic','long');let chosen;
const seal=x.desk.freeze('medic',{event:long,choose:v=>{
  assert.ok(v.changes>1 && v.facts.length===1);assert(!JSON.stringify(v).includes('scrapings'));
  chosen=v.pool.find(n=>!v.ordinary.includes(n)&&!v.fixed.includes(n));assert(chosen);
  return [...v.ordinary.filter(n=>n!==v.ordinary.find(n=>!['Cure Wounds','Healing Word'].includes(n))),chosen];}});
result(seal,{job:8,branch:0}).finish();assert(medic.actor.prepared.has(chosen));
assert.throws(()=>medic.prepare(long,initial));
const wiz=x.rest('reader','short');let newBook;
assert.throws(()=>x.desk.freeze('reader',{event:wiz,choose:v=>{assert.equal(v.changes,1);newBook=v.pool.find(n=>!v.ordinary.includes(n));
  assert(newBook);return [...v.ordinary.slice(1),newBook];}}),/study actual book/);
const fixed=x.rest('singer','long');result(x.desk.freeze('singer',{event:fixed,choose:()=>assert.fail('fixed list')}),{job:4,branch:0}).finish();
const one=x.rest('ranger','long');result(x.desk.freeze('ranger',{event:one,choose:v=>{assert.equal(v.changes,1);return v.ordinary;}}),{job:3,branch:0}).finish();
console.log('actual short/long, wrong actor, missing book, daily/fixed/one-replacement and replay checks');
// Genuine earlier slot expenditure competes with the field. Wounded bodies,
// hands, concentration, class counters and individual use history carry in.
const cost=medic.sourceInventory.find(g=>g.resource==='Healing Word' && g.families?.includes('slot'));
const req={actorId:'medic',claim:{spell:'Healing Word',grantId:cost.grantId,route:'slot'}};
const snap=medic.io.snapshot(),[price]=medic.io.enumerate(req,snap);assert(price);assert(medic.io.commit(req,{...price,expectedVersion:snap.version}));
medic.actor.hp-=4;medic.actor.temp=2;medic.actor.channel--;medic.actor.con='prior-effect';medic.actor.used.add('previous-use');
scout.actor.hp=0;scout.actor.stable=true;scout.actor.failures=1;
// Explicit arrival condition: a bonus is available but a slot has already
// been expended on this turn. Dispatch itself must NOT clear either flag.
medic.actor.bonus=true;
const a=x.duty('medic',1,1);let v=a.control.view();assert.deepEqual(v.attempts.map(d=>d.kind),['administer']);
assert.throws(()=>a.control.act({...v.attempts[0],target:'singer'}));a.control.step();assert.throws(()=>a.finish(),/progress/);
x.session.advanceTo(x.clock()+6);const paid=a.finish();assert.equal(paid.effects[0].before,0);assert.equal(paid.effects[0].after,scout.actor.hp);
assert.equal(scout.actor.failures,0);assert.equal(scout.actor.stable,false);assert(scout.actor.hp>=4&&scout.actor.hp<=10);
assert.equal(paid.payments.length,1);assert.deepEqual([paid.payments[0].before,paid.payments[0].after],[1,0]);
assert(!x.inv.inspect('red').alive);assert.deepEqual(paid.after.slots,paid.before.slots);assert.deepEqual(paid.after.resources,paid.before.resources);
assert.equal(paid.after.con,'prior-effect');assert.equal(paid.after.bonus,false);assert.equal(paid.before.hp,paid.after.hp);
const again=x.duty('medic',11);assert.deepEqual(again.control.view().attempts,[]);assert.deepEqual(again.finish().after,paid.after);
// Second party never inherits the first party's injury or equipment. Negative
// line of sight vs a real paid cast whose target moves before completion.
const op=y.members.medic,patient=y.members.scout;patient.actor.hp=1;
const denied=y.duty('medic',1);assert.deepEqual(denied.control.view().attempts,[]);denied.finish();
y.state.visible=true;y.state.range=20;const missed=y.duty('medic',1);const d=missed.control.view().attempts.find(d=>d.spell==='Healing Word');assert(d);
missed.control.act(d);y.state.range=61;y.session.advanceTo(6);const fail=missed.finish();assert.equal(patient.actor.hp,1);assert.equal(fail.payments.length,1);
assert.equal(fail.after.slots[0],fail.before.slots[0]-1);assert.deepEqual(fail.effects,[]);assert(fail.events.some(e=>e.type==='failure'));
y.rest('medic','long');y.state.range=5;const good=y.duty('medic',1,0,true);assert(!good.control.view().attempts.some(d=>d.spell==='Cure Wounds'));
good.control.act(good.control.view().attempts.find(d=>d.spell==='Healing Word'));y.session.advanceTo(y.clock()+6);const heal=good.finish();assert(patient.actor.hp>1);
assert.equal(heal.payments[0].spell,'Healing Word');assert.equal(heal.effects[0].after,patient.actor.hp);assert.equal(op.actor.bonus,false);
const field=x.duty('scout',12), field2=y.duty('scout',12);assert.deepEqual(field.control.view().attempts,field2.control.view().attempts);
for(const [f,z] of [[field,x],[field2,y]]){f.control.step();z.session.advanceTo(z.clock()+6);const r=f.finish();assert.equal(r.effects[0].dc,z.state.dc);}
console.log('spent slots, held unit, HP and actual effects across two duties, interruption/range and receiver DC isolation');
const before=medic.io.snapshot(),diag=openFieldDiagnostic(picks[1]);assert.equal(diag.budget.reduce((s,n)=>s+n,0),2);
assert.deepEqual(diag.budget.slice(0,3),[0,0,2]);const isolated=diag.run({job:6,branch:1});assert.equal(isolated.mode,'isolated-local-budget');
assert.deepEqual(medic.io.snapshot(),before);assert.throws(()=>diag.run({job:6,branch:0}));
