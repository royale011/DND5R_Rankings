import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const load=n=>import(pathToFileURL(`${process.argv[2]}/adventure/${n}.mjs`));
const {openParley,times}=await load('parley'),{nextParleyAction:choose,runParleyPlan}=await load('parley_policy');
const {cardContract}=await load('card_contracts');
const ids=['Wizard','Bard','Rogue','Sorcerer'], [W,B,R,S]=ids;
const T='trade-authority',H='hostage-authority',G='warden',cut=times['hostage-window'];
const start=(h,id,op,details={})=>{const seat=h.seat(id);return seat.start(seat.quote({adapterId:op,...details}));};
function act(h,id,op,d){const {due}=start(h,id,op,d);h.advance(due);}
const walk=(h,id,to,person)=>act(h,id,'walk',{to,...(person?{person}:{})});
const urge=(h,id,target,request,approach='persuade')=>act(h,id,'urge',{target,request,approach});
const view=(h,id)=>h.seat(id).view();
function finish(h,expected){
  h.advance(times.end);const r=h.report(),o=r.objectives;assert.deepEqual(o.executionFaults,[]);
  assert.equal(o.status,'verified');assert.deepEqual(o.parts.map(p=>p.value),expected);
  assert.equal(o.value,(+expected[0]+expected[1]+2*expected[2])/4);assert.equal(r.rankEligible,false);
  assert.deepEqual(r.outcomes.map(p=>[p.id,p.status,p.value]),['trade','hostage','truce'].map((id,i)=>[id,'RECORDED',expected[i]]));
  const committed=new Set(h.audit().filter(e=>['completion','world','deadline'].includes(e.type)).map(e=>e.id));
  for(const p of r.outcomes)assert(committed.has(p.witness));return r;
}
function readings(audit,subject,field){return audit.flatMap(e=>['world','completion'].includes(e.type)?e.effects.filter(o=>o.subject===subject&&o.field===field).map(o=>({at:e.at,by:e.actorId,value:o.value,id:e.id})):[]);}
// Only public landmarks, personal observations and the seats' own due times.
function runSeats(h){const calendar=new Set(Object.values(times));while(h.now()<times.end){
  for(const id of ids){const seat=h.seat(id),d=choose(seat.view());if(!d)continue;
    if(d.prepare)seat.prepare(d.prepare);else calendar.add(seat.start(seat.quote(d)).due);}
  h.advance(Math.min(...[...calendar].filter(t=>t>h.now())));
}}
function market(h){h.advance(times.dawn);walk(h,B,'market');}
function yard(h,id=R){walk(h,id,'market');walk(h,id,'yard');}
function divert(h,id=R){urge(h,id,G,'fetch-medicine');h.advance(h.now()+120);assert.equal(view(h,id).visible.guardOnDuty,false);}
function rescueDoor(h){act(h,R,'unlock',{method:'tools'});act(h,R,'open-door');walk(h,R,'cell');}
function escort(h,id,who){walk(h,id,'yard',who);walk(h,id,'refuge',who);}
function bonded(h,id,target){act(h,id,'take-bond',{item:target===T?'toll-bond':'asylum-writ'});}

test('the night alarm interrupts actual plans without permitting overlapping rests',()=>{
  const h=openParley({night:'alarm',release:'renege'});
  const decisions=runParleyPlan(h,times);
  const r=finish(h,[true,false,true]);
  assert.deepEqual(decisions.filter(([t,id,d])=>t===600&&d.abandoned).map(x=>x[1]),[B]);
  assert.deepEqual(decisions.filter(([t,id,d])=>t===600&&d.adapterId==='long-rest').map(x=>x[1]),[W,R,S]);
  assert.equal(r.notes.find(e=>e.kind==='prepared').at,32406);
  assert.equal(r.rests.filter(e=>e.type==='period-finished').length,3);
  const late=openParley({night:'alarm'});runSeats(late);finish(late,[true,true,true]);
  assert.equal(late.report().rests.filter(e=>e.type==='period-finished').length,0);
});

test('a scheduled actor checks the yard before attempting a separate rescue',()=>{
  for(const [visitor,brief,release,rescued,by] of [
    [R,'exchange','honor',true,G],[R,'exchange','renege',true,R],
    [W,'lock','renege',true,W],[W,'exchange','renege',false,null]]){
    const h=openParley({night:'alarm',office:'expires',brief,release});
    runParleyPlan(h,times,{visitor});
    const result=finish(h,[false,rescued,true]);
    const released=readings(h.audit(),'hostage','custody').filter(r=>r.value==='released');
    assert.equal(released.length,Number(rescued));
    if(by)assert.equal(released[0].by,by);
    const paid=h.audit().filter(e=>e.type==='payment'&&e.accepted&&e.payment.cost.spell==='Knock');
    assert.equal(paid.length,Number(by===W));
    if(by===G)assert(!result.notes.some(n=>n.kind==='reply'&&n.target===G));
  }
});

test('one source party from evening through inspection; two original deadlines and one-hour intermission',()=>{
  const h=openParley(),instances=h.party.actors.map(m=>[m.id,m.actor,m.io]);assert.equal(h.report().objectives.status,'incomplete');
  assert(h.report().outcomes.every(p=>p.value===null&&p.status==='UNRESOLVED'));
  const c=cardContract('4B');assert.equal(c.criteriaRevision.id,'4B-actual-hostage-release-v1');assert.equal(c.criteriaRevision.executionBound,false);
  assert.equal(times.second-times['trade-window'],3600);assert.equal(cut-times['trade-window'],7200);
  runSeats(h);const r=finish(h,[true,true,true]),audit=h.audit();assert.equal(r.criteria,c.criteriaRevision.id);
  for(const [id,a,io] of instances){assert.equal(a.p.level,17);assert.equal(h.party.actors.find(m=>m.id===id).actor,a);assert(h.ownsIO(id,io));}
  assert.deepEqual(r.rests.filter(e=>e.type==='period-finished').map(e=>e.rested).sort((a,b)=>a-b),[3600,28800,28800,28800,28800]);
  assert.deepEqual(r.notes.filter(x=>x.kind==='inspection').map(x=>[x.sector,x.clear]),[['market',true],['yard',true]]);
  const receipt=readings(audit,'hostage','custody').at(-1);assert.equal(receipt.by,G);assert.equal(receipt.value,'released');assert(receipt.at<cut);
  assert.deepEqual([r.positions.Iri,r.positions.Fen],['refuge','refuge']);
  assert.deepEqual(readings(audit,'trade-road','access').map(x=>x.value),['barred','east-only','agreed-scope']);
  assert.equal(readings(audit,'marshal','trade-authorization').at(-1).by,T);
  assert.equal(readings(audit,'trade-road','access').at(-1).by,'marshal');
  assert.deepEqual([T,H].map(id=>readings(audit,id,'orders').at(-1).by),[T,H]);
  const exchanges=audit.filter(e=>e.type==='completion'&&e.adapterId==='offer-bond');assert.equal(exchanges.length,2);
  assert(exchanges.every(e=>e.effects[0].kind==='custody'&&e.effects[0].toHolder===e.target));
});

test('same initial view, same decisions; clerk actually heard, actual window, actual prepared paid Knock, unopened door',()=>{
  const a=openParley(),b=openParley({brief:'exchange',night:'alarm',office:'claimant',border:'incursion',seed:923});
  for(const id of ids){assert.deepEqual(view(a,id),view(b,id));assert.deepEqual(choose(view(a,id)),choose(view(b,id)));}
  const before=view(a,W);assert(before.book.includes('Knock'));assert(!before.ordinaryPrepared.includes('Knock'));
  for(const h of [a,b]){act(h,W,'consult');assert.equal(view(h,R).facts.length,0);assert.throws(()=>h.seat(W).prepare(['Knock']),/rest/);start(h,W,'long-rest');}
  a.advance(28806);b.advance(28806);
  assert.equal(view(a,W).preparation,'long-rest');const swap=choose(view(a,W));a.seat(W).prepare(swap.prepare);
  assert.equal(view(a,W).ordinaryPrepared.length,before.ordinaryPrepared.length);assert.throws(()=>a.seat(W).prepare(swap.prepare));
  assert.equal(view(b,W).preparation,null);assert.equal(view(b,W).rest.paused.interruptions,1);assert.throws(()=>b.seat(W).prepare(swap.prepare));
  assert(!view(b,W).own.state.prepared.includes('Knock'));assert(!b.report().rests.some(e=>e.type==='recovery-applied'));
  for(const h of [a,b]){h.advance(times.dawn);yard(h,W);}
  assert.throws(()=>start(b,W,'unlock',{method:'knock'}),/payable/);
  const snapshot=view(a,W).own.state;const {due}=start(a,W,'unlock',{method:'knock'});
  assert.deepEqual(view(a,W).own.state.slots,snapshot.slots.map((v,i)=>v-Number(i===1)));
  assert.throws(()=>start(a,W,'walk',{to:'market'}),/occupied/);a.advance(due);
  assert.deepEqual([view(a,W).visible.locked,view(a,W).visible.doorOpen],[false,false]);
  assert.throws(()=>start(a,W,'open-door'),/guard/);assert.equal(a.report().positions.Fen,'cell');
  assert.equal(a.audit().filter(e=>e.type==='payment'&&e.accepted&&e.payment.cost.spell==='Knock').length,1);
  finish(a,[false,false,false]);
});

test('known clue is not a completed rest; resumed interruption costs another hour and misses trade',()=>{
  const h=openParley({night:'alarm'});act(h,W,'consult');start(h,W,'long-rest');h.advance(600);
  assert.match(view(h,W).facts[0].value,/lock/);assert.equal(view(h,W).busy,false);assert.throws(()=>h.seat(W).prepare(['Knock']));
  const {due}=start(h,W,'long-rest');assert.equal(due,6+9*3600);h.advance(due);assert(due>times['trade-window']);
  assert.equal(view(h,W).preparation,'long-rest');walk(h,W,'market');assert.throws(()=>urge(h,W,T,'trade'),/audience/);
  const g=openParley({brief:'exchange'});act(g,W,'consult');act(g,W,'long-rest');assert.equal(choose(view(g,W)),null);
});

test('physical rescue: guard position, held tools, skill expertise, opening, both identities and actual escorted exits',()=>{
  const h=openParley();h.advance(times.dawn);yard(h);assert.throws(()=>start(h,R,'unlock',{method:'tools'}),/guard/);
  assert.throws(()=>walk(h,R,'cell'),/guard/);divert(h);rescueDoor(h);assert.throws(()=>start(h,R,'walk',{to:'yard',person:'image-of-Fen'}));
  escort(h,R,'Iri');assert.equal(h.report().positions.Fen,'cell');assert.deepEqual(readings(h.audit(),'hostage','custody').map(x=>x.value),['detained']);
  walk(h,R,'yard');walk(h,R,'cell');escort(h,R,'Fen');const r=finish(h,[false,true,false]);
  const {check}=r.notes.find(n=>n.kind==='lock');assert.deepEqual([check.skill,check.dc,check.modifier,check.floor,check.faces.length],['Sleight of Hand',15,17,10,2]);
  assert.equal(check.total,Math.max(10,...check.faces)+17);assert.equal(view(h,R).own.state.mod.Tools,11);
  assert.equal(readings(h.audit(),'hostage','custody').at(-1).by,R);assert(!r.notes.some(n=>n.kind==='delivery'));
});

test('strict release cutoff: actual final exit one second before, at, and after; not stopping at unlock',()=>{
  for(const offset of [-1,0,1]){const h=openParley();h.advance(cut-300);yard(h);divert(h);rescueDoor(h);
    escort(h,R,'Iri');walk(h,R,'yard');walk(h,R,'cell');walk(h,R,'yard','Fen');h.advance(cut+offset-12);walk(h,R,'refuge','Fen');
    assert.equal(readings(h.audit(),'hostage','custody').at(-1).at,cut+offset);finish(h,[false,offset<0,false]);}
});

test('trade: real principal or current scoped commission only; exact cutoff records performance but not credit',()=>{
  for(const office of ['principal','delegate','claimant','limited','revoked','expires']){
    const h=openParley({office});market(h);urge(h,B,T,'trade');finish(h,[['principal','delegate'].includes(office),false,false]);
    const audit=h.audit(),road=readings(audit,'trade-road','access'),auth=readings(audit,'marshal','trade-authorization');
    if(office==='claimant'){
      assert.equal(road.at(-1).by,'claimant');assert.equal(road.at(-1).value,'agreed-scope');
      assert.equal(auth.at(-1).value,'agreed-scope-in-force');assert.deepEqual(readings(audit,'claimant','trade-authorization').map(r=>r.value),['none']);
      assert(h.report().notes.some(n=>n.kind==='delivery'&&n.to==='marshal'&&!n.received));
    }
    if(['revoked','expires','limited'].includes(office))assert.deepEqual(road.map(r=>r.value),['barred','east-only']);
    if(['revoked','expires'].includes(office)){
      const second=audit.find(e=>e.type==='completion'&&e.adapterId==='lift'&&e.declaration.gate==='west');assert(second);
      assert(second.startedAt<auth.at(-1).at&&auth.at(-1).at<=second.at);assert.equal(auth.at(-1).by,office==='revoked'?T:null);
    }
  }
  for(const delta of [-1,0,1]){const h=openParley();market(h);h.advance(times['trade-window']-30+delta);urge(h,B,T,'trade');
    finish(h,[delta<0,false,false]);assert.equal(readings(h.audit(),'trade-road','access').at(-1).at,times['trade-window']+delta);}
});

test('no road & no release needed for 50%; two orders, delivery, actual stand-down, inspection and continuing authority',()=>{
  for(const [tradeTruce,hostageTruce,border,truce] of [['keep','keep','outside',true],['limited','keep','clear',false],['keep','missed','clear',false],['expires','keep','clear',false],['keep','withdraw','clear',false],['keep','keep','incursion',false]]){
    const h=openParley({tradeTruce,hostageTruce,border});bonded(h,S,H);market(h);urge(h,B,T,'ceasefire');h.advance(times.second);yard(h,S);act(h,S,'offer-bond',{target:H});urge(h,S,H,'ceasefire');
    const r=finish(h,[false,false,truce]),audit=h.audit(),samples=readings(audit,'protected-area','inspection');
    if(hostageTruce==='missed'){assert.equal(readings(audit,H,'orders').at(-1).value,'ceasefire-in-force');assert(r.notes.some(n=>n.kind==='delivery'&&n.from===H&&!n.received));assert.equal(samples.at(-1).value,'danger-in-scope');}
    if(hostageTruce==='withdraw'){assert(samples.some(s=>s.value==='safe-agreed-scope'));assert.equal(readings(audit,H,'orders').at(-1).value,'withdrawn');assert.equal(samples.at(-1).value,'danger-after-inspection');}
    if(tradeTruce==='expires')assert.equal(readings(audit,T,'orders').at(-1).at,times['next-day']);
    if(border==='incursion')assert.equal(samples.at(-1).value,'danger-in-scope');
    if(border==='outside')assert.equal(r.positions.intruder,'infirmary');
  }
});

test('hesitant: actual roll and personal same-way failure cooldown; unwilling and willing do not roll',()=>{
  const h=openParley({attitude:'hostile',seed:1});h.advance(times.dawn);walk(h,W,'market');urge(h,W,T,'trade','threaten');urge(h,W,T,'trade');
  const replies=h.report().notes.filter(n=>n.kind==='reply');assert.equal(replies[0].disposition,'unwilling');assert.equal(replies[0].check,null);
  const c=replies[1].check;assert.equal(c.faces.length,2);assert.equal(c.dc,16);assert.equal(c.modifier,view(h,W).own.state.mod.Persuasion);assert.equal(c.total,Math.min(...c.faces)+c.modifier);assert(!c.passed);
  assert.throws(()=>urge(h,W,T,'trade'),/wait/);walk(h,B,'market');urge(h,B,T,'trade');finish(h,[true,false,false]);
});

test('separate reneging, unsupported paths and private tickets cannot manufacture receipts',()=>{
  const h=openParley({release:'renege'}),seat=h.seat(W);assert.throws(()=>h.seat(T));
  for(const adapterId of ['issue','deliver','inspect','set-score','Teleport','cast-illusion'])assert.throws(()=>seat.quote({adapterId}),/gap/);
  const q=seat.quote({adapterId:'consult'});assert.throws(()=>h.seat(R).start(q),/foreign/);assert.throws(()=>seat.start(structuredClone(q)),/copied/);
  assert.throws(()=>seat.quote({adapterId:'consult',released:true}),/unbound/);h.advance(1);assert.throws(()=>seat.start(q),/stale/);
  runSeats(h);const r=finish(h,[true,false,true]);assert.equal(r.positions.Fen,'cell');assert(r.notes.some(n=>n.kind==='countermand'&&n.by===H));
  assert(!readings(h.audit(),'hostage','custody').some(r=>r.value==='released'));
});

test('undelivered release vs warden hearing the order vs physically walking out',()=>{
  for(const missed of [false,true]){const h=openParley();bonded(h,S,H);h.advance(times.second);yard(h,S);act(h,S,'offer-bond',{target:H});
    if(missed)divert(h,S);urge(h,S,H,'release');h.advance(h.now()+12);
    assert.equal(h.report().notes.find(n=>n.kind==='delivery').received,!missed);
    assert.equal(view(h,S).visible.locked,true);assert.equal(view(h,S).visible.guardOnDuty,!missed);
    const r=finish(h,[false,!missed,false]);assert.equal(r.positions.Iri,missed?'cell':'refuge');}
});

test('a guard returning during the last escort blocks that arrival, without undoing the first',()=>{
  const h=openParley();h.advance(times.dawn);yard(h);divert(h);const returns=h.now()+600+120;
  rescueDoor(h);escort(h,R,'Iri');walk(h,R,'yard');walk(h,R,'cell');walk(h,R,'yard','Fen');
  h.advance(returns-10);walk(h,R,'refuge','Fen');assert.equal(view(h,R).visible.guardOnDuty,true);
  const r=finish(h,[false,false,false]);assert.deepEqual([r.positions.Iri,r.positions.Fen],['refuge','yard']);
});

test('a concurrent errand cannot silently discard the release or shorten the actual absence',()=>{
  for(const [remaining,release,rescue,credit] of [
    [1800,'honor',false,true], [920,'honor',false,false],
    [1800,'renege',false,false], [1800,'honor',true,true],
  ]){
    const h=openParley({release});
    bonded(h,B,H);
    h.advance(times.dawn);yard(h,B);yard(h,R);
    h.advance(times.second);act(h,B,'offer-bond',{target:H});
    const u=cut-remaining;
    h.advance(u);
    start(h,B,'urge',{target:H,request:'release',approach:'persuade'});
    h.advance(u+14);urge(h,R,G,'fetch-medicine');
    h.advance(u+144);
    assert.equal(h.report().positions.warden,'infirmary');
    if(rescue){rescueDoor(h);escort(h,R,'Iri');}
    h.advance(u+863);
    assert.equal(h.report().positions.warden,'infirmary');
    assert.equal(h.report().positions.Fen,'cell');
    h.advance(u+864);
    assert.equal(h.report().positions.warden,'yard');
    const r=finish(h,[false,credit,false]);
    const arrivals=h.audit().filter(e=>e.type==='completion'&&e.changes?.some(c=>['Fen','Iri'].includes(c.id)&&c.at==='refuge'));
    const accepted=release==='honor';
    assert.deepEqual(arrivals.map(e=>e.actorId),accepted?[rescue?R:G,G]:[]);
    if(accepted&&!rescue)assert.equal(arrivals[1].at,u+920);
    assert.equal(r.positions.Fen,accepted?'refuge':'cell');
    assert(!r.notes.some(n=>n.kind==='obsolete-task'));
  }
});

test('concurrent unlocking and a handoff do not reroll, duplicate a passenger or erase payment',()=>{
  for(const magicFirst of [true,false]){
    const h=openParley({brief:'lock'});
    act(h,W,'consult');act(h,W,'long-rest');h.seat(W).prepare(choose(view(h,W)).prepare);
    h.advance(times.dawn);yard(h,W);yard(h,R);divert(h);
    const first=magicFirst?W:R,second=magicFirst?R:W;
    const unlock=id=>start(h,id,'unlock',{method:id===W?'knock':'tools'});
    const {due}=unlock(first);h.advance(due-5);const later=unlock(second);
    h.advance(later.due);
    const attempts=h.report().notes.filter(n=>n.kind==='lock');
    assert.equal(attempts.length,2);
    assert.ok(attempts[0].unlocked);
    assert.equal(attempts[1].skipped,'already-unlocked');
    assert.equal(attempts[1].check,null);
    assert.equal(h.audit().filter(e=>e.type==='payment'&&e.accepted&&e.payment.cost.spell==='Knock').length,1);
    assert.equal(h.report().notes.filter(n=>n.kind==='knock-sound').length,1);
    act(h,R,'open-door');walk(h,R,'cell');walk(h,W,'cell');
    const move=start(h,R,'walk',{to:'yard',person:'Iri'});
    assert(!view(h,W).visible.people.includes('Iri'));
    assert.throws(()=>start(h,W,'walk',{to:'yard',person:'Iri'}),/unavailable/);
    h.advance(move.due);walk(h,W,'yard');
    start(h,W,'walk',{to:'refuge',person:'Iri'});
    walk(h,R,'cell');escort(h,R,'Fen');
    const r=finish(h,[false,true,false]);
    assert.deepEqual([r.positions.Iri,r.positions.Fen],['refuge','refuge']);
    assert.equal(readings(h.audit(),'hostage','custody').filter(x=>x.value==='released').length,1);
  }
});
