// Check actual rescue receipts and terminal accounting; no controller reads these.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const [folder,request]=process.argv.slice(2);
const {openStormCove,playCove}=await import(pathToFileURL(resolve(folder,'storm_cove.mjs')));
const people=['pinned','unconscious','kitchen'];
const wet='Create or Destroy Water',door='Dimension Door',eye='Arcane Eye';
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');

function inspect({label,world,policy}){
  const game=openStormCove(world),r=playCove(game,policy);
  assert.equal(r.coverage.rankEligible,false);
  assert.equal(r.collapsed,false);
  const {relief,coveDay,nightAt,fireAt}=r;
  const events=game.session.audit(),starts=events.filter(e=>e.type==='start');
  const end=events.filter(e=>e.type==='completion');
  const actions=name=>end.filter(e=>e.adapterId===name);
  const party=game.party.actors.map(m=>m.id).sort();
  assert.deepEqual(game.session.assessment().executionFaults,[]);
  assert.ok(r.at>=nightAt&&end.every(e=>e.at<nightAt));
  assert.ok(events.every(e=>e.declaration?.event!=='collapse'&&
    !(e.effects??[]).some(x=>x.value==='roof-collapsed')));
  const [rescues,vane]=r.cardAssessment.parts;
  assert.deepEqual([rescues.weight,vane.weight],[[65,1],[35,1]]);
  const sourceSafe=[];
  const arrived=people.map(id=>{
    const witness=end.find(e=>e.at>=fireAt&&e.changes.some(c=>c.id===id&&c.from!=='fire-safe'&&c.at==='fire-safe'));
    if(!witness)return null;
    const target=r.victims.find(v=>v.id===id);
    assert.ok(!witness.after[id].state.dead&&witness.effects.some(x=>x.kind==='transfer'&&x.ids.includes(id)));
    assert.ok(!target.dead&&target.hp>0&&target.at==='fire-safe'&&witness.at<relief.at);
    sourceSafe.push(id);
    return witness.at-fireAt;
  });
  assert.deepEqual(sourceSafe,relief.rescued);
  assert.equal(relief.lost.length,r.victims.filter(v=>v.dead).length);
  if(relief.state==='declined'){
    assert.equal(relief.lost.length,3);
    assert.equal(actions('rescue').length,0);
    assert.equal(rescues.value,0);
  }else if(relief.unresolved.length){
    assert.equal(rescues.value,null);
    assert.equal(relief.lost.length,0);
  }else assert.equal(rescues.value,sourceSafe.length/3);
  if(relief.state!=='clear'){
    assert.equal(actions('mayor').length,0);
    assert.ok(!starts.some(e=>e.adapterId==='journey'&&e.declaration.to!=='fire-safe'));
    assert.equal(vane.value,null);
  }
  const buckets=new Set(),water={};
  for(const e of end.filter(e=>['bucket','quench'].includes(e.adapterId))){
    const {item,method,target}=e.declaration;
    assert.equal(item,e.actorId+'-pail');
    if(method==='fill'){
      assert.ok(!buckets.has(item));buckets.add(item);continue;
    }
    assert.ok(buckets.delete(item)&&target);
    assert.ok(e.effects.some(x=>x.subject===item&&x.value==='thrown'));
    water[target]=(water[target]??0)+0.5;
  }
  for(const t of coveDay.water){
    assert.equal(t.delivered,water[t.id]??0);
    assert.ok(t.delivered<=(world.loadsPerFire??2)*0.5);
  }
  const first=actions('mayor')[0];
  if(first){
    assert.equal(relief.delayed.length,0);
    assert.equal(relief.unresolved.length,0);
    assert.ok(coveDay.ready&&r.fireOut&&coveDay.water.every(t=>!t.remaining));
    assert.ok(r.fireGeometry.patches.every(p=>p.out));
    assert.ok(end.filter(e=>e.adapterId==='quench').every(e=>e.at<=first.startedAt));
    assert.ok(first.startedAt>=relief.at);
  }
  const shop=coveDay.purchase;
  const {initialCp,remainingCp,reservedCp,spentCp}=r.equipmentAllocation;
  assert.ok(remainingCp>=0&&remainingCp===shop.balance);
  assert.equal(spentCp+remainingCp+reservedCp,initialCp);
  assert.equal(shop.balance,shop.initial-2500*shop.receipts.length);
  assert.ok(shop.receipts.length<=1&&actions('buy-tools').length===shop.receipts.length);
  if(shop.receipts.length)assert.ok(actions('buy-tools')[0].changes.some(c=>c.id==='rogue-tools'&&c.holder==='rogue'));
  const spells=end.filter(e=>e.adapterId.startsWith('cast:')).map(e=>{
    const role=e.actorId,name=e.adapterId.slice(5),rank=e.payment.cost.slotRank;
    const paid=events.filter(p=>p.type==='payment'&&p.actionId===e.actionId&&p.accepted);
    assert.equal(paid.length,1);
    assert.ok(e.payment.paid&&e.payment.claim.spell===name&&e.before[role].state.prepared.includes(name));
    assert.equal(paid[0].before[role].state.slots[rank-1]-paid[0].after[role].state.slots[rank-1],1);
    if(name===wet)assert.ok(role==='cleric'&&rank===3&&e.effects.some(x=>x.subject==='tavern'&&x.value==='doused'));
    return [role,name,rank,e.at];
  });
  assert.equal(events.filter(e=>e.type==='payment'&&e.accepted&&e.adapterId.startsWith('cast:')).length,spells.length);
  const rain=spells.filter(s=>s[1]===wet);
  assert.ok(!rain.length||(rain.length===1&&world.prepareWater&&policy.rain!=='save'));
  if(rain.length&&policy.rain==='wait')assert.ok(rain[0][3]>=fireAt+12);
  if(policy.rain==='now'&&world.prepareWater&&!policy.fire?.decline)assert.equal(rain.length,1);
  const transit=spells.filter(s=>s[1]===door);
  assert.ok(transit.length<=2);
  const spent={};
  for(const m of game.party.actors){
    const own=spells.filter(x=>x[0]===m.id);
    assert.deepEqual(m.actor.slots,m.actor.p.slots.map((n,i)=>n-own.filter(c=>c[2]===i+1).length));
    spent[m.id]=[...m.actor.slots];
  }
  const rest=r.restReceipts.filter(e=>e.kind==='short-rest');
  if(rest.length){
    assert.deepEqual(rest.map(e=>e.actorId).sort(),party);
    assert.ok(actions('short-rest').every(e=>e.at-e.startedAt===3600));
  }
  if(policy.scouting==='meet'&&coveDay.scout.report&&policy.rest){
    const m=coveDay.scout.report.at;
    assert.equal(rest.length,(world.safeSeconds??3600)>=3606?4:0);
    if(rest.length)assert.ok(rest.every(e=>e.at===m+3600));
  }
  const prep=coveDay.scout.periods;
  for(const event of prep){
    assert.ok(r.restReceipts.some(a=>a.actorId==='wizard'&&a.id===event.id&&a.at===event.at&&a.kind===event.window));
    if(event.choice){
      assert.ok(event.readable);
      assert.deepEqual(event.before.filter(x=>!event.after.includes(x)),[event.choice[0]]);
      assert.deepEqual(event.after.filter(x=>!event.before.includes(x)),[event.choice[1]]);
    }
  }
  for(const [role,,,at] of transit){
    assert.ok(coveDay.plans.some(p=>p.zone==='cove'&&p.id===role&&p.at<=at&&p.offer));
    if(!world.survey)assert.ok(role==='wizard'&&coveDay.eye.picture?.at<at&&spells.some(x=>x[1]===eye&&x[3]<at));
  }
  const take=actions('take'),install=actions('install');
  const installed=['B6-gem','B13-gem'].map(id=>{
    const e=install.find(a=>a.declaration.item===id);
    if(!e)return null;
    const picked=take.find(a=>a.declaration.item===id);
    const home=actions('journey').filter(a=>a.declaration.to==='square'&&a.startedAt>=picked.at&&a.at<=e.at);
    assert.deepEqual(home.map(a=>a.actorId).sort(),party);
    assert.equal(e.actorId,policy.carrier??'rogue');
    if(e.actorId!=='rogue')assert.ok(actions('give').some(a=>a.at>=picked.at&&a.at<=home[0].startedAt&&
      a.changes.some(c=>c.id===id&&c.oldHolder==='rogue'&&c.holder===e.actorId)));
    assert.ok(e.changes.some(c=>c.id===id&&c.at==='vane'&&c.holder===null&&c.oldHolder===e.actorId));
    return e.at;
  });
  if(vane.value!==null)assert.equal(vane.value,installed.every(x=>x!==null));
  const booked=events.filter(e=>e.type==='payment'&&e.accepted&&e.adapterId==='cast:'+door);
  const firstObserved=booked.length?hash([booked[0].actorId,booked[0].at,booked[0].declaration,
    booked[0].before[booked[0].actorId].state.slots,booked[0].after[booked[0].actorId].state.slots]):null;
  const seq=starts.map(e=>[e.at,e.actorId,e.declaration]);
  const firstPaid=starts.findIndex(e=>e.adapterId==='cast:'+door);
  return {seed:world.seed,label,rankEligible:false,arrived,relief,saved:sourceSafe.length,lost:relief.lost.length,
    untilExit:relief.at-fireAt,brief:first?first.startedAt-fireAt:null,water,spells,stocks:spent,installed,
    at:nightAt,vane:vane.value,rest:rest[0]?.at??null,book:prep.map(t=>[t.window,t.choice]),
    contact:r.alarm,steps:coveDay.eye.log.length,report:coveDay.scout.report?.zone??null,
    purchased:coveDay.purchase.receipts.length,gaps:r.coverage.gaps.map(g=>[g.part,g.reason]),
    firstObserved,firstPaid:firstPaid<0?null:hash(seq.slice(0,firstPaid+1)),witness:hash(seq)};
}
for(const job of JSON.parse(request))console.log(JSON.stringify(inspect(job)));
