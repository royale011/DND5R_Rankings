import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const load=n=>import(pathToFileURL(process.argv[2]+'/'+n+'.mjs'));
const {openMuseum}=await load('museum'),{shelter,reachQuay,take,play,deliver}=await load('museum_script');
const open=(condition='gala',seed=924)=>openMuseum({condition,seed});
const finish=(trial,options)=>{play(trial.player,options);return trial.result();};
const movement=r=>r.events.flatMap(e=>(e.effects??[]).filter(x=>x.kind==='transfer').map(x=>[e,x]));
const base=open(), lead=base.player.ids[0], last=base.player.ids.at(-1);
const initialView=base.player.view(lead);
assert.deepEqual(initialView.observation.facts,[]); // no active resolver callback / no null-frame clock
assert.ok(initialView.represented.some(c=>c.sourceRef));
for(const condition of ['diverted','changed-berth','late-contact'])assert.deepEqual(open(condition).player.view(lead),initialView);
const r=finish(base);
assert.equal(r.assessment.scorable,true);assert.equal(r.encounter,null);assert.equal(r.at,14400);
assert.equal(r.diagnostic.routeCompleted,true);assert.equal(r.object.holder,'recipient');assert.equal(r.recipient.at,'quay');
assert.equal(r.diagnostic.detentionAssessed,false);assert.equal(r.purpose,'regression-scope');assert.equal(r.publishable,false);assert.ok(r.coverageGaps.length);
assert.equal(r.participants.length,4);assert.equal(new Set(r.participants.map(a=>a.id)).size,4);
assert.equal(new Set(r.participants.map(a=>a.selection)).size,1);
for(const p of r.participants){assert.equal(p.outsideAtEvaluation,true);assert.equal(p.position.at,'quay');
  assert.deepEqual(p.state.prepared,r.initial[p.id].prepared);
  assert.ok(movement(r).some(([e,x])=>e.actorId===p.id&&x.to==='bay'));
  const rests=r.events.filter(e=>e.type==='rest-recovery'&&e.actorId===p.id);assert.equal(rests.length,1);
  assert.equal(rests[0].elapsed,3600);assert.equal(rests[0].at,7200);assert.equal(rests[0].recovery.method,'Actor.rest');}
for(const [e,x] of movement(r))assert.deepEqual(x.ids,[e.actorId]);
const reports=r.information.filter(e=>e.kind==='report');assert.equal(reports.length,3);
for(const e of reports){assert.equal(e.event.status,'resolved');assert.equal(e.event.trace.costs[0].exclusiveSeconds,6);
  assert.ok(e.received.facts.some(f=>f.subject==='service-bay'&&f.provenance.from===lead));}
for(const c of r.checks){assert.equal(c.basis.sourceRef,r.participants.find(p=>p.id===c.actor).selection);assert.equal(c.total,c.roll+c.basis.modifier);
  const [field,k]=c.basis.field.split('.');assert.equal(r.initial[c.actor][field][k],c.basis.nativeValue);
  assert.ok(c.roll>=1&&c.roll<=20);assert.equal(c.success,c.total>=c.dc);}
const carrier=finish(open(),{omitHandoff:true});assert.equal(carrier.object.holder,lead);assert.equal(carrier.object.at,'quay');
assert.equal(carrier.diagnostic.everyoneOut,true);assert.equal(carrier.diagnostic.intactHandoff,false);
const left=finish(open(),{leaveBehind:true});assert.equal(left.diagnostic.intactHandoff,true);assert.equal(left.diagnostic.everyoneOut,false);
assert.equal(left.participants.find(p=>p.id===last).position.at,'bay');assert.equal(left.participants.filter(p=>p.outsideAtEvaluation).length,3);
const late=finish(open('late-contact'));assert.ok(late.authoritySchedule.at>late.deadline);assert.equal(late.recipient.at,'approach');
assert.equal(late.diagnostic.intactHandoff,false);assert.equal(late.object.holder,lead);
const diverted=finish(open('diverted'));assert.equal(diverted.diagnostic.routeCompleted,true);assert.equal(diverted.recipient.at,'annex');
assert.ok(movement(diverted).some(([,x])=>x.ids[0]==='recipient'&&x.from==='quay'&&x.to==='annex'));
// Both are present at declaration. The signed receipt is not complete when
// the receiver relocates; an earlier identity observation isn't co-location.
const moved=open('changed-berth'),m=moved.player;shelter(m);reachQuay(m);
assert.ok(!m.view(lead).attempts.some(d=>d.adapterId==='receipt')); // not yet identified
assert.ok(take(m,lead,'observe'));m.wait(7799);assert.ok(take(m,lead,'receipt'));
assert.equal(moved.result().object.holder,lead);assert.equal(moved.result().observedHandoff,false);
assert.ok(moved.result().events.some(e=>e.adapterId==='receipt'&&e.type==='failure'&&e.elapsed===12&&!e.modelError));
deliver(m);m.wait(14400);assert.equal(moved.result().diagnostic.routeCompleted,true);
// Deadline wins the exact completion tie, despite a legal start and custody.
const budget=open(),b=budget.player;shelter(b);reachQuay(b);take(b,lead,'observe');b.wait(14388);take(b,lead,'receipt');
const expired=budget.result();assert.equal(expired.object.holder,lead);assert.equal(expired.diagnostic.routeCompleted,false);
assert.ok(expired.events.some(e=>e.type==='interruption'&&e.reason==='deadline'&&e.elapsed===12));
// Real RNG only. Find a failed ordinary inspection, not a mocked die, false
// skill callback or hand-set ability. This is a counterexample, not a rate.
let failure=false;
for(let seed=1;seed<=64&&!failure;seed++){const t=open('gala',seed),p=t.player;
  for(let i=0;i<10&&!failure;i++){
    const prior=p.now(),known=p.view(lead).observation.facts;take(p,lead,'investigate');
    const result=t.result(),event=result.information.at(-1).event;
    if(event.status==='failed'){failure=true;assert.ok(!result.checks.at(-1).success);assert.equal(p.now()-prior,300);
      assert.equal(event.trace.costs[0].exclusiveSeconds,300);assert.deepEqual(p.view(lead).observation.facts,known);}
  }}assert.ok(failure,'expected a failed paid investigation with the actual source profile');
const fight=open();fight.player.wait(14400);const stalled=fight.result();assert.equal(stalled.at,7200);
assert.equal(stalled.encounter.actors.length,4);assert.equal(stalled.diagnostic,null);assert.equal(stalled.object.holder,null);
assert.ok(stalled.participants.every(p=>p.position.at==='gallery'&&p.state.hp===stalled.initial[p.id].hp));
assert.ok(stalled.coverageGaps.some(g=>g.reason.includes('turn handler')));
