// Isolated opt-in runs. Only the referee reads this transcript.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const [base,request]=process.argv.slice(2);
const {openStormCove,playCove}=await import(pathToFileURL(resolve(base,'storm_cove.mjs')));
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');

function check({world,rest,label,shareRoute}){
  assert.equal(world.survey,false);
  const h=openStormCove(world);
  const party=h.party.actors, mage=party.find(x=>x.id==='wizard'), {actor}=mage;
  const receipts=()=>h.session.audit();
  const r=playCove(h,{rest,caster:'available',shareRoute});
  const log=receipts(), end=log.filter(e=>e.type==='completion'), starts=log.filter(e=>e.type==='start');
  assert.equal(r.coverage.rankEligible,false);
  assert.deepEqual(h.session.assessment().executionFaults,[]);
  assert.equal(r.at>=r.nightAt,true);
  assert.ok(end.every(e=>e.at<r.nightAt));
  const crew=party.map(p=>p.id).sort();
  const {eye,briefings,scout}=r.coveDay;
  assert.ok(!briefings.some(b=>b.itinerary));
  const windows=scout.periods.filter(p=>p.window==='short-rest');
  const changed=windows.filter(p=>p.choice);
  assert.ok(windows.length<=Number(rest));
  if(changed.length){
    const [w]=changed;
    assert.equal(changed.length,1);
    assert.ok(w.readable&&rest&&world.field.book==='carried'&&!w.survey);
    assert.deepEqual(w.choice,['Invisibility','Arcane Eye']);
    assert.deepEqual(w.before.filter(n=>!w.after.includes(n)),['Invisibility']);
    assert.deepEqual(w.after.filter(n=>!w.before.includes(n)),['Arcane Eye']);
    assert.ok(r.restReceipts.some(e=>e.id===w.id&&e.at===w.at&&e.kind==='short-rest'&&e.actorId==='wizard'));
  }
  const actions=name=>end.filter(e=>e.adapterId===name);
  const moves=actions('guide-eye'), route=actions('describe-return-route');
  const paid=end.filter(e=>e.adapterId.startsWith('cast:'));
  const DD='cast:Dimension Door', EYE='cast:Arcane Eye';
  const cast=actions(EYE),transit=actions(DD);
  const spent=[];
  assert.equal(starts.filter(e=>e.adapterId.startsWith('cast:')).length,paid.length);
  assert.ok(paid.length<=3);
  for(const e of paid){
    assert.ok(e.actorId==='wizard'&&e.payment.paid&&e.payment.timing==='start'&&e.payment.cost.slotRank===4);
    assert.equal(e.payment.claim.spell,e.adapterId.slice(5));
    assert.ok(e.before.wizard.state.prepared.includes(e.payment.claim.spell));
    spent.push([e.at,e.payment.claim.spell,4]);
  }
  assert.deepEqual(actor.slots.map((n,i)=>actor.p.slots[i]-n),[0,0,0,spent.length,0,0,0,0,0]);
  for(const id of crew.filter(id=>id!=='wizard')){
    const info=h.view(id).observation.visible.coveDay;
    assert.equal(info.eye,null);assert.equal(info.survey,null);
  }
  assert.equal(cast.length,Number(!!eye.sensor));
  assert.equal(route.length,Number(!!eye.direction));
  assert.equal(eye.log.length,moves.length);
  if(eye.sensor){
    assert.equal(changed.length,1);
    assert.equal(route.length,1);
    assert.notEqual(shareRoute,false);
    assert.deepEqual(eye.direction.walked,['cove','B1','B2','B5-lock']);
    const history=end.filter(e=>e.at<=route[0].startedAt)
      .flatMap(e=>e.changes??[]).filter(c=>c.id==='rogue').map(c=>c.at);
    let seenAt=-1;
    for(const zone of [...eye.direction.walked,'B6-room','cove']){
      seenAt=history.indexOf(zone,seenAt+1);
      assert.ok(seenAt>=0,'report requires actual scout movement through '+zone);
    }
    assert.ok(route[0].at>changed[0].at&&route[0].actorId==='rogue'&&route[0].at-route[0].startedAt===6);
    assert.ok(actions('open-passage').some(e=>e.at<=route[0].startedAt));
    assert.ok(actions('take').some(e=>e.at<=route[0].startedAt&&e.declaration.item==='B6-gem'&&e.actorId==='rogue'));
    assert.equal(eye.sensor.id,cast[0].actionId);
    assert.equal(cast[0].channel,'main');
    assert.ok(cast[0].at>=route[0].at&&eye.sensor.until===cast[0].at+3600);
    const seen=new Set();
    for(const [i,e] of moves.entries()){
      assert.equal(e.channel,'bonus');
      assert.equal(e.actorId,'wizard');
      assert.ok(e.at>=cast[0].at&&e.at<eye.sensor.until&&!seen.has(e.at));
      seen.add(e.at);
      assert.equal(e.before.wizard.state.con,'Arcane Eye');
      const leg=eye.log[i];
      assert.ok(leg.id===e.actionId&&leg.feet>0&&leg.feet<=30&&leg.at===e.at);
      assert.equal(leg.from,i?eye.log[i-1].to:'cove');
    }
    assert.notEqual(actor.con,'Arcane Eye');
  }
  if(eye.picture){
    assert.equal(eye.picture.id,moves.at(-1).actionId);
    assert.equal(eye.log.at(-1).to,'B13-entry');
    assert.equal(eye.sensor.status,'visualized');
    assert.ok(!eye.log.some(s=>s.obstructed));
    for(const x of transit){
      assert.ok(eye.picture.at<x.at&&x.declaration.companion==='rogue');
      const i=transit.indexOf(x);
      assert.ok(actions('offer-passage').some(a=>a.actorId==='rogue'&&a.declaration.to==='wizard'&&
        a.at>(i?transit[0].at:eye.picture.at)&&a.at<=x.at));
    }
  }else assert.equal(transit.length,0);
  const vane=r.cardAssessment.parts.find(p=>p.id==='vane');
  const receiptsByItem=Object.fromEntries(['B6-gem','B13-gem'].map(id=>[id,
    actions('install').filter(e=>e.declaration.item===id).map(e=>[e.id,e.at])]));
  const physical=Object.values(receiptsByItem).every(events=>events.length===1);
  if(vane.value!==null)assert.equal(vane.value,physical);
  else assert.ok(vane.reasons.length>0);
  if(physical){
    assert.ok(eye.picture&&transit.length===2);
    assert.deepEqual(transit.map(e=>e.declaration.to),['B13-entry','cove']);
    const returning=actions('journey').filter(e=>e.at>transit[1].at&&e.declaration.to==='square');
    assert.deepEqual(returning.map(e=>e.actorId).sort(),crew);
    for(const id of ['B6-gem','B13-gem']){
      const [take]=actions('take').filter(e=>e.declaration.item===id);
      const [install]=actions('install').filter(e=>e.declaration.item===id);
      assert.ok(take&&install&&take.at<install.at&&returning.every(e=>e.at<install.at));
      assert.ok(install.changes.some(c=>c.id===id&&c.at==='vane'&&c.oldHolder===install.actorId&&c.holder===null));
    }
  }
  const first=receiptsByItem['B6-gem'].length===1;
  const rescueCount=Math.round(r.cardAssessment.parts[0].value*3);
  assert.ok([0,1,2,3].includes(rescueCount));
  const declarations=starts.map(e=>[e.at,e.actorId,e.declaration]);
  function prefix(index){
    const at=starts.findIndex(e=>e.actionId===moves[index-1]?.actionId);
    return hash(at<0?declarations:declarations.slice(0,at+1));
  }
  return {label,seed:world.seed,first,physical,receiptsByItem,rescueCount,gaps:vane.reasons,changed:!!changed.length,heard:!!eye.direction,spent,
    sensor:eye.sensor?.status??null,travel:transit.length,steps:eye.log,visualized:!!eye.picture,
    attempted:!!cast.length,vane:vane.value,unresolved:vane.value===null,untilBarrier:prefix(5),
    untilThreat:prefix(7),untilLanding:prefix(8),actions:hash(declarations),rankEligible:false};
}
for(const job of JSON.parse(request))console.log(JSON.stringify(check(job)));
