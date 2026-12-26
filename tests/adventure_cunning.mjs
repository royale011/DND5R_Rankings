import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync,writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const [dir,traceFile]=process.argv.slice(2);
const {recoveryEpisode}=await import(pathToFileURL(dir+'/adventure/cunning_scene.mjs'));
const packet=JSON.parse(readFileSync(dir+'/packet.json')),traces=[];
const person=(h,level)=>h.people.get('warlock-'+level);
function spend(h,m){
  const payments=[];
  while(m.actor.slots.some(n=>n>0))payments.push(h.payOne(m.id));
  assert(payments.length>0);return payments;
}
function rite(h,m){const action=h.startRite(m.id);h.session.advanceTo(action.due);return action;}
function rest(h,m,kind){
  assert.equal(h.session.currentTurn(m.id),null);
  h.party.rests.begin(m.id,kind);h.session.advanceTo(h.session.now+(kind==='short'?3600:28800));
  return h.party.rests.apply(h.party.rests.finish(m.id).recovery);
}
function record(h,label){traces.push({label,at:h.session.now,actors:h.party.actors.map(m=>({id:m.id,
  state:m.io.snapshot(),cunning:m.magicalCunning?.view()??null,history:m.magicalCunning?.audit()??[]})),
  rests:h.party.rests.history(),audit:h.session.audit(),gaps:[...h.party.gaps],rankEligible:false});}

test('actual source ownership and 2/10/11/16/17/19/20 capacities preserve the separate Pact pool',()=>{
  const h=recoveryEpisode();assert.equal(person(h,1).magicalCunning,undefined);
  for(const [level,maximum,cap] of [[2,2,1],[10,2,1],[11,3,2],[16,3,2],[17,4,2],[19,4,2],[20,4,4]]){
    const m=person(h,level),state=m.magicalCunning.view(),sel=packet.selections[`Warlock:${level}:0:0:0:0`];
    assert.equal(state.maximumSlots,maximum);assert.equal(state.recoveryMaximum,cap);
    assert.equal(state.masterRef!==null,level===20);assert.equal(sel.warlockCunning.sourceId,m.selection);
    assert.equal(state.usage,'ready');assert.deepEqual(m.actor.p.slots,sel.profile.slots);
  }
  assert.equal(h.session.now,0);record(h,'source-ownership-and-capacity');
});

test('actual paid slots recover only after the full minute, rounded correctly at 2/11/17/20',()=>{
  for(const [level,expected] of [[2,1],[11,2],[17,2],[20,4]]){
    const h=recoveryEpisode(),m=person(h,level),identity=m.actor,io=m.io;
    const payments=spend(h,m),before=m.io.snapshot(),slotIndex=m.magicalCunning.view().pactRank-1;
    const a=h.startRite(m.id),start=h.session.now;
    h.session.advanceTo(a.due-1);assert.equal(m.actor.slots[slotIndex],0);assert.equal(m.magicalCunning.view().usage,'ready');
    assert(m.magicalCunning.view().pending);h.session.advanceTo(a.due);
    assert.equal(h.session.now,start+60);assert.equal(m.actor.slots[slotIndex],expected);
    assert.equal(m.magicalCunning.view().usage,'used');assert.equal(m.actor,identity);assert.equal(m.io,io);
    assert.equal(m.actor.slotTurn,before.state.slotTurn,'non-spell recovery does not clear slot-per-turn history');
    assert.equal(m.actor.spent,before.state.spent);assert.deepEqual([...m.actor.used].sort(),before.state.used);
    assert.deepEqual([...m.actor.prepared].sort(),before.state.prepared);
    assert.equal(h.session.audit().filter(x=>x.actionId===a.actionId&&x.type==='payment').length,0);
    assert.equal(payments.length,m.magicalCunning.view().maximumSlots);record(h,'paid-pool-recovered-'+level);
  }
});

test('using the rite while full is legal, restores zero, consumes the same use and has no V/S/M requirement',()=>{
  const h=recoveryEpisode({voice:false,heldItems:true}),m=person(h,2),before=m.io.snapshot(),items=h.inventory.history(),slotTurn=m.actor.slotTurn;
  assert.equal(m.magicalCunning.view().wouldRecover,0);assert.equal(m.magicalCunning.view().available,true);
  rite(h,m);assert.deepEqual(m.actor.slots,before.state.slots);assert.equal(m.magicalCunning.view().usage,'used');
  const done=m.magicalCunning.audit().find(r=>r.kind==='rite-completed');assert.equal(done.recovered,0);
  assert.equal(m.actor.slotTurn,slotTurn);assert.equal(m.io.snapshot().state.slotTurn,before.state.slotTurn);assert.deepEqual(h.inventory.history(),items);
  assert.throws(()=>h.startRite(m.id),/already used/);record(h,'full-pool-no-components');
});

test('Mystic Arcanum expenditure remains expended after Cunning and Eldritch Master',()=>{
  const h=recoveryEpisode(),m=person(h,20);
  const paid=h.payOne(m.id,{route:'arcanum'});assert.equal(paid.choice.route,'arcanum');
  assert(m.actor.used.has(paid.choice.spell));spend(h,m);
  const used=[...m.actor.used].sort();rite(h,m);
  assert.deepEqual([...m.actor.used].sort(),used);assert(m.actor.used.has(paid.choice.spell));
  assert.deepEqual(m.actor.slots,m.actor.p.slots);record(h,'arcanum-not-restored');
});

test('real Short Rest restores Pact slots but does not grant another Cunning use',()=>{
  const h=recoveryEpisode(),m=person(h,11);spend(h,m);rite(h,m);
  const sr=rest(h,m,'short');assert.equal(sr.status,'applied');assert.equal(sr.event.origin,'physical-period');
  assert.deepEqual(m.actor.slots,m.actor.p.slots);assert.equal(m.magicalCunning.view().usage,'used');
  assert.throws(()=>h.startRite(m.id),/already used/);
  const lr=rest(h,m,'long');assert.equal(lr.status,'applied');assert.equal(m.magicalCunning.view().usage,'ready');
  assert.throws(()=>h.party.rests.consume(lr.event,'magical-cunning-recovery'),/already consumed/);
  assert.throws(()=>h.party.rests.consume(structuredClone(lr.event),'magical-cunning-recovery'),/foreign/);
  record(h,'physical-rests-have-distinct-recovery');
});

test('unknown initial use is explicit; a real completed Long Rest establishes a fresh use',()=>{
  const h=recoveryEpisode({history:'unknown'}),m=person(h,2);
  assert.equal(m.magicalCunning.view().usage,'unknown');assert(m.magicalCunning.view().contextGaps.length);
  assert.throws(()=>h.startRite(m.id),/execution gap/);
  rest(h,m,'long');assert.equal(m.magicalCunning.view().usage,'ready');rite(h,m);
  assert.equal(m.magicalCunning.view().usage,'used');record(h,'unknown-history-to-real-long-rest');
});

test('one hour of interrupted Long Rest grants only real Short Rest recovery; completion later refreshes use',()=>{
  const h=recoveryEpisode({history:'used'}),m=person(h,11);spend(h,m);
  h.party.rests.begin(m.id,'long');h.session.advanceTo(h.session.now+3600);
  const hp=m.actor.hp;m.actor.hit(1,h.dice,true);assert.equal(m.actor.hp,hp-1);
  const recovery=h.party.rests.interrupt(m.id,{kind:'damage',damage:1,sourceRef:'fixture:actual-one-point-damage-boundary'});
  const sr=h.party.rests.apply(recovery);assert.equal(sr.event.origin,'interrupted-long-rest');
  assert.equal(sr.event.kind,'short-rest');assert.equal(m.magicalCunning.view().usage,'used');
  h.party.rests.resume(m.id);h.session.advanceTo(h.session.now+8*3600);
  const lr=h.party.rests.apply(h.party.rests.finish(m.id).recovery);
  assert.equal(lr.event.kind,'long-rest');assert.equal(m.magicalCunning.view().usage,'ready');
  record(h,'damaged-rest-resumes-with-real-extra-hour');
});

test('interrupted rite retains time and slots, leaves use unresolved, and a genuine LR clears only its current gap',()=>{
  const h=recoveryEpisode(),m=person(h,17);spend(h,m);const before=m.actor.slots.slice(),a=h.startRite(m.id);
  h.session.schedule({at:h.session.now+30,adapterId:'cunning:interrupt-boundary',sourceRef:'fixture:external-task-change',actor:m.id});
  h.session.advanceTo(a.due);assert.deepEqual(m.actor.slots,before);
  assert.equal(m.magicalCunning.view().usage,'interrupted-unresolved');
  assert.throws(()=>h.startRite(m.id),/execution gap/);
  assert([...h.party.gaps].some(x=>x.includes('Interrupted non-spell rite')));
  const earlier=m.magicalCunning.audit();rest(h,m,'long');
  assert.equal(m.magicalCunning.view().usage,'ready');assert(![...h.party.gaps].some(x=>x.includes('Interrupted non-spell rite')));
  assert.deepEqual(m.magicalCunning.audit().slice(0,earlier.length),earlier);
  assert(m.magicalCunning.audit().some(x=>x.kind==='rite-interrupted'&&x.elapsed===30));record(h,'interrupt-history-preserved-current-gap-resolved');
});

test('one shared Session prevents duplicate work and both directions of unresolved rest overlap',()=>{
  const h=recoveryEpisode(),m=person(h,2),other=person(h,11);
  assert.throws(()=>h.session.quotes(other.id,{adapterId:'magical-cunning:'+m.id}),/foreign/);
  const a=h.startRite(m.id),restBefore=h.party.rests.state(m.id);
  assert.throws(()=>h.startRite(m.id),/already used or active/);
  assert.throws(()=>h.party.rests.begin(m.id,'short'),/rite\/rest/);
  assert.deepEqual(h.party.rests.state(m.id),restBefore);h.session.advanceTo(a.due);
  h.party.rests.begin(other.id,'long');const state=other.magicalCunning.view();
  assert(state.contextGaps.some(x=>x.includes('compatibility')));
  assert.throws(()=>h.startRite(other.id),/execution gap/);record(h,'same-clock-mutual-occupation');
});

test('quotation is pure, old quotes cannot repeat completion, and unbound incapacity is not presented as RAW prohibition',()=>{
  const h=recoveryEpisode(),m=person(h,2),a=h.session.quotes(m.id,{adapterId:'magical-cunning:'+m.id})[0];
  const before=m.io.snapshot(),random=h.dice.x,now=h.session.now,history=m.magicalCunning.audit();
  for(let i=0;i<5;i++){h.session.view(m.id);h.session.quotes(m.id,{adapterId:'magical-cunning:'+m.id});m.magicalCunning.view();}
  assert.deepEqual(m.io.snapshot(),before);assert.equal(h.dice.x,random);assert.equal(h.session.now,now);assert.deepEqual(m.magicalCunning.audit(),history);
  h.session.start(a);h.session.advanceTo(60);assert.throws(()=>h.session.start(a),/unknown or stale/);
  const other=person(h,11);other.actor.incapacitated=true;
  assert(other.magicalCunning.view().contextGaps.some(x=>x.includes('non-action rite')));
  assert.equal(other.magicalCunning.view().usage,'ready');other.actor.incapacitated=false;
  assert.equal(other.magicalCunning.view().available,true);record(h,'queries-and-remaining-context-gap');
});

test('Exhaustion does not invent a recovery penalty, but unsynchronized lethal state cannot recover',()=>{
  const h=recoveryEpisode(),m=person(h,11);spend(h,m);m.actor.exhaust=5;
  assert.equal(m.magicalCunning.view().durationSeconds,60);assert.equal(m.magicalCunning.view().wouldRecover,2);
  rite(h,m);assert.equal(m.actor.slots[4],2);assert.equal(m.actor.exhaust,5);
  const other=person(h,17);other.actor.exhaust=6;
  assert.equal(other.actor.dead,false,'this is an explicit unsynchronized native-state diagnostic');
  assert(other.magicalCunning.view().contextGaps.some(x=>x.includes('Exhaustion/life')));
  assert.throws(()=>h.startRite(other.id),/execution gap/);
  const third=person(h,20);spend(h,third);const a=h.startRite(third.id);third.actor.exhaust=6;
  h.session.advanceTo(a.due);assert.equal(third.actor.slots[4],0);
  assert(h.session.assessment().executionFaults.some(x=>x.reason.includes('Exhaustion/life')));
  record(h,'exhaustion-and-life-boundary');
});

test('actual nonlethal injury is not a fabricated concentration check or automatic non-spell rite interruption',()=>{
  const h=recoveryEpisode(),m=person(h,2);spend(h,m);const hp=m.actor.hp,a=h.startRite(m.id);
  h.session.schedule({at:h.session.now+30,adapterId:'cunning:damage-boundary',sourceRef:'fixture:bounded-surviving-damage',actor:m.id});
  h.session.advanceTo(a.due);assert.equal(m.actor.hp,hp-1);assert.equal(m.actor.slots[0],1);
  assert.equal(m.magicalCunning.view().usage,'used');assert.equal(h.session.assessment().executionFaults.length,0);
  record(h,'non-spell-rite-does-not-add-concentration');
});

test('recovery is capped by half the maximum, not half the number currently expended',()=>{
  const h=recoveryEpisode(),m=person(h,11);
  h.payOne(m.id);h.payOne(m.id);assert.equal(m.actor.slots[4],1);
  assert.equal(m.magicalCunning.view().maximumSlots,3);assert.equal(m.magicalCunning.view().wouldRecover,2);
  rite(h,m);assert.equal(m.actor.slots[4],3);
  assert.equal(m.magicalCunning.audit().find(r=>r.kind==='rite-completed').recovered,2);
  record(h,'two-expended-of-three-recovers-two');
});

process.on('exit',()=>{if(traceFile)writeFileSync(traceFile,JSON.stringify(traces,null,2)+'\n');});
