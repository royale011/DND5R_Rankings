import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const load=dir=>import(pathToFileURL(`${dir}/adventure/fieldcare.mjs`));
const [{runFieldCare:run},{runFieldCare:martial}]=await Promise.all(process.argv.slice(2).map(load));
const sum=a=>a.reduce((n,x)=>n+x,0);
const pay=r=>r.turns.flatMap(t=>t.payments);
const peopleMoves=r=>r.movements.filter(m=>m.id!=='medic');
const starts=r=>r.turnLog.filter(t=>t.id==='patient-a' && t.kind==='turn-start');
const standard=new Map();

function verifySlotDebit(t){
  const uses=t.payments.filter(p=>p.route==='slot');
  assert(uses.length<=1);
  const expected=t.beforeSlots.slice();
  for(const p of uses){
    assert.equal(p.spell,t.declaration.spell);
    assert.equal(p.slotRank,t.declaration.rank);
    assert.equal(p.printRef.pointer,p.spell==='Cure Wounds'?'/spell/86':'/spell/180');
    assert(expected[p.slotRank-1]>0);
    expected[p.slotRank-1]--;
    const receipt=t.events.find(e=>e.type==='payment');
    assert.equal(receipt.accepted,true);
    assert.equal(receipt.at,t.startedAt);
    assert(t.events.some(e=>e.type!=='payment' && e.actionId===receipt.actionId));
  }
  assert.deepEqual(t.afterSlots,expected);
}
for(const tier of [1,2,3,4])for(const cell of ['1.0','1.1','11.0','11.1']){
  const r=run({tier,cell});
  standard.set(`${tier}/${cell}`,r);
  const [job,branch]=cell.split('.').map(Number), rescue=job===1;
  assert.equal(r.rankEligible,false);
  assert(!Object.hasOwn(r,'score'));
  assert.equal(r.rounds,rescue?2:3);
  assert.equal(r.startedAt,0);
  assert.equal(r.closedAt,6*r.rounds);
  assert.equal(r.turns.length,r.rounds);
  assert.equal(r.outcomes.length,rescue?1:3);
  assert.equal(new Set(r.outcomes.map(p=>p.id)).size,r.outcomes.length);
  assert.deepEqual(r.final.prepared,r.arrival.prepared);
  assert.deepEqual(r.arrival.medicSlots,r.opening.medicSlots);
  let slots=r.opening.medicSlots;
  for(const [i,t] of r.turns.entries()){
    assert.equal(t.projectRef,`data/strength/inputs/editorial/field-prompts.json#/${(job*2+branch)*4+tier-1}`);
    assert(t.prompt.length);
    assert.deepEqual([t.cell.job,t.cell.branch,t.cell.tier],[job,branch,tier]);
    assert.deepEqual([t.startedAt,t.finishedAt],[i*6,(i+1)*6]);
    assert.deepEqual(t.beforeSlots,slots);
    verifySlotDebit(t);
    slots=t.afterSlots;
  }
  assert.deepEqual(r.final.medicSlots,slots);
  assert.equal(r.injuries.length,r.outcomes.length);
  for(const [i,o] of r.outcomes.entries()){
    const initial=r.opening.patients[i],final=r.final.patients[i];
    assert.equal(r.injuries[i].id,o.id);
    assert.equal(final.id,initial.id);
    assert.equal(r.injuries[i].after,initial.hp);
    assert(r.injuries[i].before>initial.hp);
    assert.equal(o.netHp,final.hp-initial.hp);
    assert(final.hp<=final.maxHp);
    assert.equal(o.netHp,o.restored.reduce((n,h)=>n+h.after-h.before,0));
    assert(o.netHp>0);
  }
  if(rescue){
    const o=r.outcomes[0], [first]=peopleMoves(r);
    assert.equal(r.opening.patients[0].hp,0);
    assert(r.opening.patients[0].prone && !r.opening.patients[0].dead);
    assert.deepEqual(o.fromZero,[6]);
    assert.deepEqual(o.awakeOnOwnTurns,[1,2]);
    assert.equal(o.arrivedAt,branch?12:6);
    assert.equal(o.aliveAtSafety,true);
    assert(first.stood && first.dash);
    assert.equal(first.feet,branch?45:30);
    assert.equal(first.id,o.id);
    assert.deepEqual(r.final.patients[0].place,o.safety);
    assert.equal(pay(r).length,1); // no extra treatment just because the slot exists
  }else{
    assert.deepEqual(r.opening.patients.map(p=>p.place.x),branch?[-45,0,45]:[10,10,10]);
    assert.equal(new Set(r.opening.patients.map(p=>JSON.stringify(p.place))).size,3);
    assert.equal(peopleMoves(r).length,0); // treatment does not teleport patients
    assert.equal(new Set(r.turns.map(t=>t.declaration.target)).size,3);
    assert.equal(pay(r).length,3);
  }
}
assert.equal(standard.get('4/1.1').turns[0].declaration.spell,'Healing Word');
assert.equal(standard.get('4/1.1').turns[0].people.find(p=>p.id==='patient-a').feet,60);
assert(pay(standard.get('4/11.0')).every(p=>p.slotRank>1));
const split=standard.get('1/11.1');
assert(split.movements.filter(m=>m.id==='medic').length>=2);
assert(split.turns.some(t=>t.people.some(p=>p.id==='patient-c' && p.feet>60)));

// Prior care costs a real slot to heal the same medic on the same clock.
// Keep the patient, party and held item fixed. Change only the priority.
const both={tier:3,cell:'11.0',stock:'held'};
const spellFirst=run({...both,priority:'spell'}), vialFirst=run(both);
assert.deepEqual(spellFirst.opening,vialFirst.opening);
assert.equal(spellFirst.turns[0].declaration.kind,'cast');
assert.equal(vialFirst.turns[0].declaration.kind,'administer');
assert.equal(spellFirst.turns[0].declaration.target,vialFirst.turns[0].declaration.target);
assert.equal(spellFirst.final.potion.quantity,1);
assert.equal(vialFirst.final.potion.quantity,0);
assert.equal(martial({cell:'1.0',stock:'held',priority:'spell'}).final.potion.quantity,0);
assert.throws(()=>run({...both,priority:'after-roll'}),/unsupported/);
// Using a vial must not also debit a spell slot.
const stocked=run({cell:'1.0',prior:true,stock:'held',lockMain:true});
verifySlotDebit(stocked.priorCare);
assert.equal(stocked.priorCare.effects[0].target,'medic');
assert.equal(stocked.priorCare.effects[0].before,stocked.injuries[0].after);
assert.equal(stocked.priorCare.payments.length,1);
assert.equal(stocked.startedAt,6);
assert.equal(stocked.closedAt,18);
assert.deepEqual(stocked.priorCare.beforeSlots,stocked.arrival.medicSlots);
assert.deepEqual(stocked.priorCare.afterSlots,stocked.opening.medicSlots);
assert.equal(sum(stocked.opening.medicSlots),sum(stocked.arrival.medicSlots)-1);
assert.deepEqual(stocked.final.medicSlots,stocked.opening.medicSlots);
assert.deepEqual(stocked.mainReservations.map(x=>[x.from,x.until]),[[6,12],[12,18]]);
const [vial]=pay(stocked);
assert.deepEqual([vial.actorId,vial.itemId,vial.before,vial.after,vial.at],['medic','red-vial',1,0,12]);
assert.match(vial.sourceRefs[0],/#\/item\/1672$/);
assert(stocked.opening.potion.held && !stocked.final.potion.alive);
assert.equal(stocked.outcomes[0].arrivedAt,12);
assert.equal(stocked.turns[0].events[0].channel,'bonus');
const locked=run({cell:'1.0',stock:'packed',lockMain:true});
assert.equal(locked.turns[0].declaration.spell,'Healing Word');
assert.equal(locked.turns[0].events.find(e=>e.type==='completion').channel,'bonus');
assert.equal(locked.final.potion.quantity,1);
assert.equal(locked.final.potion.held,false);

// A mundane medic gets no phantom potion or healing from the occupation.
const noStock=martial({cell:'1.0',stock:'packed',seed:11});
assert.equal(noStock.picks[0],'Rogue:3:0:0:0:0');
assert.equal(pay(noStock).length,0);
assert.equal(noStock.final.potion.quantity,1);
assert.deepEqual(starts(noStock).map(t=>[t.deathSave,t.after.failures,t.after.dead]),[[true,2,false],[true,3,true]]);
assert.equal(noStock.outcomes[0].arrivedAt,null);
assert.equal(peopleMoves(noStock).length,0);
const realStock=martial({cell:'1.0',stock:'held',seed:11});
assert.equal(pay(realStock).length,1);
assert.equal(realStock.outcomes[0].aliveAtSafety,true);
assert.equal(realStock.final.potion.quantity,0);

// A living and awake character can still be unable to evacuate.
const bound=run({cell:'1.0',environment:'bound'});
assert.deepEqual(bound.outcomes[0].fromZero,[6]);
assert.deepEqual(bound.outcomes[0].awakeOnOwnTurns,[1,2]);
assert.equal(bound.outcomes[0].aliveAtSafety,false);
assert.equal(bound.outcomes[0].arrivedAt,null);
assert(bound.final.patients[0].restrained && bound.final.patients[0].prone);
assert.equal(peopleMoves(bound).length,0);
const boundMedic=run({tier:4,cell:'1.1',environment:'bound-medic'});
assert.equal(pay(boundMedic).length,0);
assert.equal(boundMedic.movements.length,0);
assert.equal(boundMedic.turns[0].people.find(p=>p.id==='patient-a').feet,90);

const late=run({cell:'1.1',environment:'late'});
assert.deepEqual(late.outcomes[0].fromZero,[6]);
assert.deepEqual(late.outcomes[0].awakeOnOwnTurns,[2]);
assert(starts(late)[0].deathSave);
assert.equal(late.outcomes[0].arrivedAt,null);
assert.deepEqual(peopleMoves(late).map(m=>[m.at,m.feet]),[[6,45]]);
const relapse=run({cell:'1.1',environment:'relapse'});
assert.deepEqual(relapse.injuries.map(i=>[i.id,i.at,i.phase,i.after]),
  [['patient-a',0,'opening',0],['patient-a',6,'relapse',0]]);
assert.deepEqual(relapse.outcomes[0].fromZero,[6,12]);
assert.equal(relapse.outcomes[0].arrivedAt,null);
assert.equal(pay(relapse).length,2);

const hidden=run({cell:'1.0',environment:'obscured',seed:3});
assert.equal(pay(hidden).length,0);
assert(hidden.turns.every(t=>t.people.every(p=>p.id!=='patient-a')));
assert.deepEqual(hidden.outcomes[0].fromZero,[]);
assert.deepEqual(hidden.outcomes[0].recoveredOnOwnSave,[6]);
assert.equal(hidden.outcomes[0].arrivedAt,6);

// Confirmation: same observable position and same first declaration as the
// standard case, then actual movement defeats reach at resolution. A slot
// paid at declaration is not returned just because the effect did not land.
const dispersing=run({cell:'11.0',environment:'dispersing'});
const normal=standard.get('1/11.0').turns[0], lost=dispersing.turns[0];
assert.deepEqual(lost.people,normal.people);
assert.deepEqual(lost.declaration,normal.declaration);
verifySlotDebit(lost);
assert.equal(lost.payments.length,1);
assert.deepEqual(lost.effects,[]);
assert(lost.events.some(e=>e.type==='failure' && /no longer in reach/.test(e.reason)));
assert(peopleMoves(dispersing).some(m=>m.id===lost.declaration.target && m.at===3 && m.feet>5));
console.log('16 Cold cells; actual spell and vial ledgers; movement, death saves, late and bound cases, and paid range failure');
