// Referee only: verify outcomes against the one continuous physical session.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const [folder,raw]=process.argv.slice(2);
const load=part=>import(pathToFileURL(resolve(folder,part+'.mjs')));
const {openStormCove,playCove}=await load('storm_cove');
const map=await load('horizon_map');
const hash=data=>createHash('sha256').update(JSON.stringify(data)).digest('hex');
const gems=['B6-gem','B13-gem'], crew=['cleric','rogue','warlock','wizard'];
const DD='Dimension Door', AE='Arcane Eye';
function run({label,world,policy}){
  const s=openStormCove(world);
  const r=playCove(s,policy);
  const trail=s.session.audit(),ends=trail.filter(e=>e.type==='completion');
  const starts=trail.filter(e=>e.type==='start');
  const events=id=>ends.filter(e=>e.adapterId===id);
  const [rescue,vane]=r.cardAssessment.parts;
  const {eye,purchase,scout,plans,briefings}=r.coveDay;
  const cutoff=r.fireAt+r.collapseRound*6;
  const visits=['pinned','unconscious','kitchen'].map(id=>{
    const e=ends.find(e=>e.at>=r.fireAt&&e.at<cutoff&&e.changes.some(c=>c.id===id&&c.at==='fire-safe'&&c.from!==c.at));
    if(!e)return null;
    assert.ok(e.after[id].state.dead===false&&e.effects.some(o=>o.kind==='transfer'&&o.ids.includes(id)&&o.to==='fire-safe'));
    return e.at-r.fireAt;
  });
  const saved=visits.filter(x=>x!==null).length;
  assert.equal(saved/3,rescue.value);
  assert.deepEqual([rescue.weight,vane.weight],[[65,1],[35,1]]);
  assert.equal(vane.value===null,!!vane.reasons?.length);
  assert.equal(r.coverage.rankEligible,false);
  assert.equal(r.cardAssessment.ranking_eligible,false);
  assert.ok(r.at>=r.nightAt&&ends.every(e=>e.at<r.nightAt));
  assert.deepEqual(s.session.assessment().executionFaults,[]);
  assert.deepEqual(trail.filter(e=>e.type==='deadline').map(e=>e.at),[r.nightAt]);
  const paid=ends.filter(e=>e.adapterId.startsWith('cast:'));
  assert.equal(starts.filter(e=>e.adapterId.startsWith('cast:')).length,paid.length);
  const costs=paid.map(e=>{
    const role=e.actorId,spell=e.adapterId.slice(5),rank=e.payment.cost.slotRank;
    assert.ok(e.payment.paid&&e.payment.timing==='start'&&e.payment.claim.spell===spell);
    assert.ok(e.before[role].state.prepared.includes(spell));
    const receipts=trail.filter(x=>x.type==='payment'&&x.accepted&&x.actionId===e.actionId);
    assert.equal(receipts.length,1);
    const [charge]=receipts;
    assert.equal(charge.before[role].state.slots[rank-1]-charge.after[role].state.slots[rank-1],1);
    return [role,spell,rank,e.at];
  });
  const stocks={};
  for(const m of s.party.actors){
    const left=m.actor.slots;
    const own=costs.filter(x=>x[0]===m.id);
    assert.deepEqual(left,m.actor.p.slots.map((count,i)=>count-own.filter(c=>c[2]===i+1).length));
    stocks[m.id]=[...left];
  }
  const rest=r.restReceipts.filter(e=>e.kind==='short-rest');
  assert.ok([0,4].includes(rest.length));
  assert.equal(events('short-rest').length,rest.length);
  if(rest.length){
    assert.deepEqual(rest.map(e=>e.actorId).sort(),crew);
    assert.equal(new Set(rest.map(e=>e.at)).size,1);
    assert.ok(events('short-rest').every(e=>e.at-e.startedAt===3600));
  }
  const swaps=[];
  for(const t of scout.periods){
    assert.ok(r.restReceipts.some(e=>e.id===t.id&&e.at===t.at&&e.actorId==='wizard'&&t.window===e.kind));
    if(!t.choice)continue;
    assert.ok(t.readable);
    const [lost,gained]=t.choice;
    assert.deepEqual(t.after.filter(n=>!t.before.includes(n)),[gained]);
    assert.deepEqual(t.before.filter(n=>!t.after.includes(n)),[lost]);
    swaps.push([t.window,lost,gained,t.at]);
  }
  const meeting=events('report-lock')[0];
  const meet=events('journey').filter(e=>e.declaration.to==='rest-stop');
  if(meeting){
    assert.equal(meeting.at-meeting.startedAt,6);
    assert.equal(scout.report.source,scout.observation.actionId);
    assert.ok(scout.observation.at<meeting.at);
    if(scout.report.zone==='rest-stop'){
      assert.deepEqual(meet.map(e=>e.actorId).sort(),crew);
      assert.ok(meet.every(e=>e.at===meeting.startedAt&&e.at-e.startedAt===3600&&
        e.changes.some(c=>c.id===e.actorId&&c.from===(e.actorId==='rogue'?'cove':'square'))));
      if(policy.rest&&meeting.at+3600<r.nightAt){
        assert.equal(rest.length,(world.safeSeconds??3600)>=3606?4:0);
        if(rest.length)assert.ok(events('short-rest').every(e=>e.startedAt===meeting.at&&e.at-meet[0].at===3606));
      }
    }
  }
  const {initialCp,spentCp,reservedCp,remainingCp}=r.equipmentAllocation;
  assert.equal(spentCp+reservedCp+remainingCp,initialCp);
  assert.ok(remainingCp>=0&&purchase.balance===remainingCp);
  assert.equal(events('buy-tools').length,purchase.receipts.length);
  if(purchase.receipts.length){
    const [buy]=events('buy-tools');
    assert.ok(purchase.receipts.length===1&&world.tools===false&&purchase.initial-purchase.balance===2500);
    assert.ok(buy.changes.some(c=>c.id==='rogue-tools'&&c.oldHolder===null&&c.holder==='rogue'));
    assert.equal(buy.at-buy.startedAt,world.shoppingSeconds??600);
    assert.ok(briefings.some(b=>b.id==='rogue'&&b.at<=buy.startedAt));
    assert.ok(events('pick-passage').every(e=>buy.at<e.at));
  }
  assert.equal(events('offer-return-plan').length,plans.length);
  const portal=events('cast:'+DD);
  for(const [i,e] of portal.entries()){
    const role=e.actorId;
    assert.equal(e.declaration.companion,'rogue');
    assert.equal(e.declaration.to,i?'cove':'B13-entry');
    assert.ok(events('offer-passage').some(a=>a.actorId==='rogue'&&a.declaration.to===role&&
      a.at<=e.at&&(!i||a.at>portal[0].at)));
    if((policy.intent??'same')!=='same'){
      const offer=plans.find(n=>n.id===role&&n.zone==='cove'&&n.at<=e.at)?.offer;
      assert.ok(offer&&offer.pay[i]===e.payment.cost.slotRank);
      if(i===1)assert.deepEqual(stocks[role],offer.remaining);
    }
    assert.ok(world.survey||(role==='wizard'&&eye.picture&&e.at>=eye.picture.at));
    if(e.changes.some(c=>c.id===role)){
      for(const id of [role,'rogue'])assert.ok(e.changes.some(c=>c.id===id&&c.at===e.declaration.to));
    }
  }
  const moves=events('guide-eye');
  assert.equal(moves.length,eye.log.length);
  assert.equal(new Set(moves.map(e=>e.at)).size,moves.length);
  if(eye.sensor){
    assert.equal(events('cast:'+AE).length,1);
    assert.equal(eye.direction.from,'rogue');
    assert.equal(eye.direction.to,'wizard');
    assert.ok(events('open-passage').some(e=>e.at<=eye.direction.at));
    assert.ok(events('take').some(e=>e.declaration.item==='B6-gem'&&e.at<=eye.direction.at));
    assert.equal(eye.direction.walked.at(-1),'B5-lock');
    assert.ok(eye.sensor.at>=eye.direction.at&&eye.sensor.until-eye.sensor.at===3600);
    assert.equal(s.view('warlock').observation.visible.coveDay.survey,null);
  }
  for(const [i,e] of moves.entries()){
    const p=eye.log[i];
    assert.ok(e.channel==='bonus'&&e.before.wizard.state.con===AE&&e.at<eye.sensor.until);
    assert.ok(p.from===map.segments[i].from&&p.to===map.segments[i].to&&p.feet===map.segments[i].feet&&p.feet<=30);
  }
  if(label.startsWith('rain')){
    assert.equal(events('cast:Create or Destroy Water').length,Number(policy.rain));
  }
  const rain=events('cast:Create or Destroy Water');
  const firePrefix=hash(starts.filter(e=>e.at<r.fireAt+18).map(e=>[e.at,e.actorId,e.declaration]));
  const extinguished=rain.some(e=>e.at<r.fireAt+18&&e.effects.some(x=>x.subject==='tavern'&&x.value==='doused'));
  if(rain.length)assert.ok(extinguished);
  const items=gems.map(id=>{
    const take=events('take').find(e=>e.declaration.item===id);
    const install=events('install').find(e=>e.declaration.item===id);
    const back=events('journey').find(e=>e.declaration.to==='square'&&e.actorId==='rogue'&&take&&e.startedAt>=take.at);
    if(take)assert.ok(take.changes.some(c=>c.id===id&&c.holder==='rogue'));
    if(install){
      assert.ok(take&&back&&back.at<=install.at&&install.changes.some(c=>c.id===id&&c.holder===null&&c.at==='vane'));
      assert.ok(install.effects.some(o=>o.field==='mount'&&o.subject===id&&o.value==='installed'));
    }
    return [take?.at??null,back?.at??null,install?.at??null];
  });
  const installed=items.every(t=>t[2]!==null);
  if(vane.value!==null)assert.equal(vane.value,installed);
  if(installed)assert.equal(portal.length,2);
  const declarations=starts.map(e=>[e.at,e.actorId,e.declaration]);
  const prefix=e=>{
    const index=starts.findIndex(d=>d.actionId===e?.actionId);
    return index<0?null:hash(declarations.slice(0,index+1));
  };
  return {seed:world.seed,label,rankEligible:false,saved,visits,firePrefix,extinguished,installed,vane:vane.value,items,
    gaps:vane.reasons??[],at:r.nightAt,paid:costs,stocks,swaps,rest:rest[0]?.at??null,plans:plans.map(p=>[p.zone,p.id,p.at,p.offer?.pay??null]),
    report:scout.report?.zone??null,seen:!!scout.observation,spentCp,remainingCp,bought:purchase.receipts.length,
    steps:moves.length,feet:eye.log.reduce((n,s)=>n+(s.obstructed?0:s.feet),0),
    observed:eye.log.filter(p=>p.observers?.some(g=>g.sight)).length,status:eye.sensor?.status??null,
    alert:r.alarm,spell:portal[0]?.actorId??null,alertB2:!!r.coveDay.b2Alert,
    untilCast:prefix(portal[0]),untilPicture:prefix(moves.at(-1)),
    beforeObstacle:prefix(moves[map.segments.findIndex(p=>p.to==='B9')]),
    beforeObservers:prefix(moves[map.segments.findIndex(p=>map.seen(p,'exposed').length)]),
    witness:hash(declarations),volunteers:events('rescue').filter(e=>e.actorId.startsWith('rescuer-')).length};
}
for(const job of JSON.parse(raw))console.log(JSON.stringify(run(job)));
