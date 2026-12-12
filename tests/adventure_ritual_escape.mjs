import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';

const {openEscape,playEscape,times}=await import(pathToFileURL(resolve(process.argv[2],'adventure/ritual_escape.mjs')));
const entry=times['temple-entry'], cutoff=times.cutoff;
const read=(e,subject,field,value)=>e.effects?.some(x=>x.kind==='observed'&&x.subject===subject&&x.field===field&&x.value===value);
const match=(subject,field,value)=>e=>read(e,subject,field,value);
const arrival=match('commoner-1','custody','admitted-at-safety');
const completion=match('summoning','portal','summoning-completed');
const collapse=match('summoning','portal','portal-collapsed');
const values=r=>Object.fromEntries(r.assessment.parts.map(p=>[p.id,p.value]));

function run(setup={},policy={},before=()=>{}){
  const t=openEscape(setup), enrolled=t.day.party.slice(), foes=t.nativeFoes();
  before(t);
  const r=playEscape(t,policy), audit=t.session.audit(), hdr=t.session.verificationHeader();
  assert.equal(t.session.now,cutoff);
  assert(Math.abs(t.day.hours*3600-cutoff)<1e-8);
  assert.equal(audit.filter(e=>e.type==='deadline'&&e.at===cutoff).length,1);
  assert.match(hdr.deadline.sourceRef,/#intake-closes$/);
  assert.deepEqual(r.assessment.executionFaults,[]);
  assert.deepEqual(r.assessment.parts.map(x=>x.weight),[[30,1],[60,1],[10,1]]);
  assert.equal(r.coverage.rankEligible,false);
  assert(t.party.actors.every((m,i)=>m.actor===enrolled[i]&&t.day.party[i]===m.actor&&t.session.ownsActorIO(m.id,m.io)));
  assert(t.nativeFoes().every((e,i)=>e===foes[i]));
  const pens=audit.find(e=>e.type==='native-reservation'&&e.zone==='pens');
  const start=audit.find(e=>e.type==='native-reservation'&&e.zone==='temple');
  assert.equal(start.at,entry);
  const first=audit.find(e=>e.actionId===start.actionId&&e.type==='native-step');
  const last=audit.filter(e=>e.actionId===pens.actionId&&e.type==='native-step').at(-1);
  for(const {id} of t.party.actors)for(const k of ['hp','slots','arcanum','pact'])
    assert.deepEqual(first.before[id].state[k],last.after[id].state[k]);
  assert(hdr.groups.party.some(id=>JSON.stringify(last.after[id].state.slots)!==JSON.stringify(hdr.actors[id].state.slots)));
  assert.equal(hdr.groups.prisoners.length,10);
  return {t,r,audit,hdr,start,pens};
}

function allMoved(e,ids,from,to,oldHolder,holder){
  assert(e);
  assert.deepEqual(e.changes.filter(p=>ids.includes(p.id)).map(p=>p.id).sort(),ids.slice().sort());
  for(const p of e.changes.filter(p=>ids.includes(p.id)))
    assert.deepEqual([p.from,p.at,p.oldHolder,p.holder],[from,to,oldHolder,holder]);
}

{
  const {t,r,audit,hdr,pens}=run();
  assert.deepEqual(values(r),{prisoners:true,stop:true,reinforcement:true});
  const sent=audit.find(match('allies','received','intelligence'));
  const intercepted=audit.find(match('allies','engagement','reinforcements'));
  assert(sent.at<entry&&sent.at<intercepted.at);
  assert(sent.changes.some(p=>p.id==='intel'&&p.oldHolder===sent.actorId&&p.holder==='allies'));
  assert.equal(intercepted.at,pens.at+12);
  assert.equal(t.session.position('dragonfang').at,'junction');
  assert.equal(t.session.position('harper-detachment').at,'junction');
  const safe=audit.find(arrival);
  assert(safe.at>entry);
  allMoved(safe,hdr.groups.prisoners,'exit-tunnel','safe','harper-guide','harper-guide');
  assert(audit.some(match('summoning','site','irrecoverable')));
}

{
  // Even a real scout report is not delivery; absence changes the column's route,
  // and actual custody changes only on physical contact with the moving group.
  const {t,r,audit,hdr,pens}=run({}, {deliver:false,scout:true});
  assert.deepEqual(values(r),{prisoners:false,stop:true,reinforcement:false});
  assert.equal(t.session.position('intel').holder,t.player.ids[0]);
  const stationed=audit.find(match('allies','engagement','column-at-exit'));
  const caught=audit.find(match('commoner-1','custody','recaptured'));
  const released=audit.find(match('commoner-1','custody','harper-guide'));
  assert.equal(stationed.at,pens.at+12);
  assert(stationed.at<released.at&&released.at<entry&&entry<caught.at);
  assert(caught.changes.some(p=>p.id==='dragonfang'&&p.from==='intercept'&&p.at==='exit-tunnel'));
  allMoved(caught,hdr.groups.prisoners,'exit-tunnel','exit-tunnel','harper-guide','dragonfang');
  assert(!audit.some(arrival));
}

{
  const {t,r,audit,hdr,start}=run({}, {deliver:false,rear:true,winchAt:entry-1}, trial=>{
    const [lead]=trial.player.ids;
    assert.throws(()=>trial.player.start(lead,{adapterId:'open-crosscut'}),/not a legal/);
    assert.throws(()=>trial.player.start(lead,{adapterId:'3e-native-reading',claim:'ritual-own-turn'}),/not a legal/);
  });
  assert.deepEqual(values(r),{prisoners:true,stop:true,reinforcement:false});
  const operator=t.player.ids.at(-1), opened=audit.find(match('crosscut','access','open'));
  assert.equal(opened.actorId,operator);
  assert.equal(opened.channel,'main');
  assert.equal(opened.elapsed,6);
  assert.equal(opened.payment,null); // physical object use, not a fabricated spell/resource
  assert(opened.startedAt<start.at&&start.at<opened.at);
  assert(!start.actors.includes(operator));
  assert(audit.filter(e=>e.actionId===start.actionId).every(e=>e.boundary?.index!==3));
  assert(audit.filter(e=>e.actionId===start.actionId).every(e=>(e.payments??[]).every(p=>p.actorId!==operator)));
  assert.deepEqual(opened.changes.map(x=>[x.id,x.oldHolder,x.holder]),[['crosscut-bolt','bolt-socket','bolt-bracket']]);
  assert.equal(t.session.position(operator).at,'winch');
  const safe=audit.find(arrival);
  assert(audit.find(match('harper-guide','route','crosscut')).at>opened.at);
  allMoved(safe,hdr.groups.prisoners,'crosscut','safe','harper-guide','harper-guide');
  assert.equal(t.session.position('dragonfang').at,'intercept');
}

{
  // On this fixed seed and route, the gate finishes exactly as the column
  // arrives. The Session observes contact before the main-action completion.
  const {r,audit}=run({}, {deliver:false,rear:true,winchAt:103});
  const caught=audit.findIndex(match('commoner-1','custody','recaptured'));
  const open=audit.findIndex(match('crosscut','access','open'));
  assert(caught>=0&&caught<open);
  assert.equal(audit[caught].at,audit[open].at);
  assert.equal(values(r).prisoners,false);
  assert(!audit.some(arrival));
}

{
  // Same rescue starts on time for the restarted rite, but not for an
  // uninterrupted one. No scripted credit for clearing the bend alone.
  const early=run({variant:'chant'}, {releaseAt:62});
  const restarted=run({variant:'restart'}, {releaseAt:62});
  assert.deepEqual(values(early.r),{prisoners:false,stop:false,reinforcement:true});
  assert.deepEqual(values(restarted.r),{prisoners:true,stop:false,reinforcement:true});
  assert(early.audit.some(match('harper-guide','route','main-exit'))&&!early.audit.some(arrival));
  const {r,audit}=restarted;
  assert.deepEqual(r.rounds.map(row=>row.progress),[1,2,2,0,1,2,3,4,5,6,7,8,9,10]);
  assert.deepEqual(r.rounds.slice(2,5).map(row=>row.chants.length),[4,4,5]);
  assert.equal(audit.find(collapse).boundary.round,4);
  const safe=audit.find(arrival), terminal=audit.find(completion);
  assert(early.audit.find(completion).at<safe.at&&safe.at<terminal.at&&terminal.at<cutoff);
  const chants=audit.filter(e=>e.payment?.claim==='ritual-own-turn');
  const key=e=>`${e.actorId}/${e.boundary.round}`;
  assert.equal(new Set(chants.map(key)).size,chants.length);
  for(const round of r.rounds){
    const paid=chants.filter(e=>e.boundary.round===round.round);
    assert.deepEqual(paid.map(e=>e.actorId),round.chants);
    for(const e of paid){
      const step=audit.find(s=>s.id===e.nativeStep);
      assert.equal(e.channel,'main');
      assert.equal(e.payment.paid,true);
      assert.deepEqual(e.payment.cost,{main:1});
      assert.equal(step.boundary.kind,'turn');
      assert.deepEqual(step.boundary,e.boundary);
      assert.equal(step.at,e.at);
      assert(read(e,e.actorId,'ritual-action','chant'));
    }
  }
  assert(!r.rounds.some(row=>row.at>terminal.at));
}

{
  const {r,audit}=run({variant:'divert',evacuation:'far'});
  assert.deepEqual(values(r),{prisoners:false,stop:null,reinforcement:true});
  assert.equal(r.rounds.at(-1).at,cutoff-1);
  assert.match(r.assessment.parts.find(p=>p.id==='stop').reasons.join(' '),/could still resume/);
  assert(!audit.some(completion)&&!audit.some(arrival));
  const held=run({variant:'chant'},{escort:false});
  assert.equal(values(held.r).prisoners,false);
  assert(held.hdr.groups.prisoners.every(id=>held.t.session.position(id).holder==='cult-custody'));
}

{
  const {r,audit}=run({variant:'chant'},{},trial=>{
    // Deliberate source-boundary probe, not a declaration of a legal Web cast.
    const mage=trial.nativeFoes()[6];
    mage.stopped=2;mage.spell='Web';
  });
  assert.equal(values(r).stop,null);
  assert(audit.some(match('wizard-9','ritual-action','unresolved')));
  assert(!audit.some(completion));
}
