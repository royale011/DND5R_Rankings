// The controller gets the itinerary and its own views. All checks below are
// after the deadline. A genuine alarm does not settle the resulting battle.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';

const [folder,request]=process.argv.slice(2);
const {openStormCove,playCove}=await import(pathToFileURL(join(folder,'storm_cove.mjs')));
const people=['pinned','unconscious','kitchen'];
const party=['wizard','cleric','warlock','rogue'];
const gems=['B6-gem','B13-gem'];
function trial({world,itinerary}){
  const s=openStormCove(world), original=s.party.actors.map(m=>[m.actor,m.io]);
  const r=playCove(s,itinerary);
  assert.equal(r.coverage.rankEligible,false);
  assert.equal(r.cardAssessment.ranking_eligible,false);
  // A queued return can be due later than nightfall. Only its interruption
  // (not the originally quoted destination or due time) then takes effect.
  assert.ok(r.at>=r.nightAt);
  assert.deepEqual(s.session.assessment().executionFaults,[]);
  const trail=s.session.audit();
  assert.deepEqual(trail.filter(e=>e.type==='deadline').map(e=>e.at),[r.nightAt]);
  const events=trail.filter(e=>e.type==='completion');
  assert.ok(events.every(e=>e.at<r.nightAt));
  const interrupted=trail.filter(e=>e.type==='interruption'&&e.reason==='deadline').map(e=>[e.actorId,e.adapterId,e.at]);
  if(r.at>r.nightAt)assert.ok(interrupted.length>0&&interrupted.every(e=>e[2]===r.nightAt));
  const find=name=>events.filter(e=>e.adapterId===name);
  const receipt=e=>[e.id,e.at,e.actorId];
  const end=r.fireAt+r.collapseRound*6;
  const saved={};
  for(const id of people){
    const arrivals=events.filter(e=>e.at<end&&e.changes.some(c=>c.id===id&&c.at==='fire-safe'&&c.from!==c.at));
    if(arrivals.length){
      const e=arrivals[0];
      assert.equal(e.after[id].state.dead,false);
      assert.ok(e.effects.some(x=>x.kind==='transfer'&&x.ids.includes(id)&&x.to==='fire-safe'));
      saved[id]=receipt(e);
    }
  }
  const [rescues,vane]=r.cardAssessment.parts;
  assert.deepEqual([rescues.id,rescues.weight,vane.id,vane.weight],['rescues',[65,1],'vane',[35,1]]);
  assert.equal(rescues.value,Object.keys(saved).length/3);
  const installed={},taken={};
  for(const id of gems){
    for(const e of find('take').filter(e=>e.declaration.item===id)){
      assert.ok(e.changes.some(c=>c.id===id&&c.holder===e.actorId&&c.oldHolder===null));
      taken[id]=receipt(e);
    }
    for(const e of find('install').filter(e=>e.declaration.item===id)){
      assert.ok(taken[id]&&!installed[id]&&taken[id][1]<e.at&&e.at<r.nightAt);
      assert.ok(e.changes.some(c=>c.id===id&&c.at==='vane'&&c.oldHolder===e.actorId&&c.holder===null));
      assert.ok(e.effects.some(o=>o.kind==='observed'&&o.field==='mount'&&o.subject===id&&o.value==='installed'));
      installed[id]=receipt(e);
    }
  }
  const journeys=find('journey').map(e=>[...receipt(e),e.declaration.to,e.at-e.startedAt]);
  const home=journeys.filter(j=>j[3]==='square'&&j[4]===7200);
  const success=gems.every(id=>installed[id]);
  if(success){
    const lastLeg=Math.max(...home.map(h=>h[1]));
    assert.ok(lastLeg<Math.min(...gems.map(id=>installed[id][1])));
    assert.deepEqual(home.filter(h=>h[1]===lastLeg).map(h=>h[2]).sort(),[...party].sort());
  }
  if(vane.value!==null)assert.equal(vane.value,success);
  else assert.ok(vane.reasons.length&&!success);
  const payments=[];
  for(const e of events.filter(x=>x.adapterId.startsWith('cast:'))){
    const spell=e.adapterId.slice(5);
    assert.ok(e.payment?.paid&&e.payment.timing==='start'&&e.payment.claim.spell===spell);
    const rank=e.payment.cost.slotRank;
    assert.ok(e.before[e.actorId].state.prepared.includes(spell)&&rank>=1);
    payments.push([...receipt(e),spell,rank]);
  }
  const book=r.coveDay.scout;
  const rest=r.restReceipts.map(e=>[e.id,e.at,e.kind,e.actorId]);
  for(const t of book.periods){
    assert.ok(rest.some(a=>a[0]===t.id&&a[1]===t.at&&a[2]===t.window&&a[3]==='wizard'));
    if(t.choice){
      const [drop,add]=t.choice;
      assert.ok(t.readable&&t.before.includes(drop)&&!t.before.includes(add));
      assert.deepEqual(t.after.filter(n=>!t.before.includes(n)),[add]);
      assert.deepEqual(t.before.filter(n=>!t.after.includes(n)),[drop]);
      if(t.window==='short-rest'&&add==='Knock')assert.ok(t.report&&t.report===book.report?.actionId&&book.report.at<t.at);
      if(t.window==='short-rest'&&add==='Dimension Door')assert.ok(t.survey&&
        r.coveDay.briefings.some(b=>b.id==='wizard'&&b.itinerary&&b.at<t.at));
    }else assert.deepEqual(t.after,t.before);
  }
  if(book.report){
    const {observation:o,report:m}=book;
    assert.ok(o.lock==='B5'&&o.actionId===m.source&&o.at<m.at);
    assert.ok(find('inspect-lock').some(e=>e.actionId===o.actionId&&e.actorId==='rogue'));
    assert.ok(find('report-lock').some(e=>e.actionId===m.actionId&&e.at-e.startedAt===6));
    const scouting=journeys.filter(j=>j[2]==='rogue'&&j[1]<=m.at&&j[4]===7200);
    assert.deepEqual(scouting.map(j=>j[3]),['cove','square']);
    assert.ok(scouting[0][1]<o.at&&o.at<scouting[1][1]);
  }
  assert.equal(book.sounds.length,payments.filter(p=>p[3]==='Knock').length);
  if(book.sounds.length){
    assert.equal(r.sensingGap,true);
    assert.equal(vane.value,null);
    const [sound]=book.sounds;
    assert.equal(sound.actionId,find('cast:Knock')[0].actionId);
    if(sound.target==='B5'){
      assert.equal(r.coveDay.passage,'unlocked');
      assert.equal(find('open-passage').length,0);
      assert.equal(r.coveDay.sideLock,true);
    }else{
      assert.equal(sound.target,'B6');
      assert.equal(r.coveDay.sideLock,false);
      assert.equal(find('open-door').length,0);
    }
  }
  const slots={};
  for(const [i,m] of s.party.actors.entries()){
    assert.equal(original[i][0],m.actor);assert.equal(original[i][1],m.io);
    assert.equal(m.id,party[i]);
    slots[m.id]=m.actor.slots.map((v,k)=>m.actor.p.slots[k]-v);
  }
  const checks=s.checks().filter(q=>['Stealth','Tools'].includes(q.skill))
      .map(q=>[q.actorId,q.skill,q.dc,q.modifier,q.floor,q.total,q.passed]);
  const contacts=s.contacts();
  return {saved,taken,installed,interrupted,observedAt:r.at,deadline:r.nightAt,collapse:end,vane:vane.value,gaps:r.coverage.gaps.filter(g=>['*','vane'].includes(g.part)).map(g=>g.reason),
    stop:contacts.find(e=>e.uncertain||e.trigger&&e.zone!=='B1'||e.seen&&e.zone!=='B1')?.zone??null,alarm:r.alarm,uncertain:r.sensingGap,checks,payments,slots,
    lockedInside:r.coveDay.sideLock,lock:r.coveDay.passage,opened:events.filter(e=>['open-passage','open-door'].includes(e.adapterId)).map(receipt),
    report:book.report,observation:book.observation,sounds:book.sounds,
    study:book.periods.map(({choice,at,window,readable,survey,report})=>({at,choice,window,readable,survey,report})),
    rest:rest.filter(a=>a[2]==='short-rest').map(a=>a[3]),journeys,
    knocks:find('cast:Knock').map(receipt),caster:payments.find(p=>p[3]==='Dimension Door')?.[2]??null,
    rankEligible:false};
}
for(const row of JSON.parse(request))console.log(JSON.stringify({...row,proof:trial(row)}));
