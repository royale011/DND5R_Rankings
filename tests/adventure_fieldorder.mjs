import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [dir]=process.argv.slice(2);
const load=p=>import(pathToFileURL(`${dir}/${p}`));
const [{openFieldOrder,runFieldOrder},{Actor},{result}]=await Promise.all([
  load('adventure/fieldorder.mjs'),load('adventure/native.mjs'),
  load('runtime/standard/tier-adventure-days/field-trial/jobs.mjs'),
]);
const terminal=duty=>duty.attachment.records.at(-1);
const events=duty=>duty.attachment.events;
const pays=duty=>events(duty).filter(e=>e.type==='payment' && e.accepted);
const row=(duty,id)=>terminal(duty).rolls.find(r=>r.id===id);
const crew=['runner','reader','watch'];
assert.throws(()=>result({}, {job:3,branch:0}),/freeze/);
assert.throws(()=>openFieldOrder({tier:5,branch:0}),/fixture/);

// Every actual inherited coordinate, each with the matched local contrast.
let altered=false;
for(const [i,level] of [3,7,11,17].entries())for(const branch of [0,1]){
  const tier=i+1, options={tier,branch,seed:41};
  const a=runFieldOrder(options), b=runFieldOrder({...options,delay:0});
  for(const run of [a,b]){
    for(const [job,duty] of [[3,run.initiative],[4,run.saves]]){
      assert.deepEqual(duty.cell,{job,branch,tier,level,locked:false,kind:job===3?'initiative':'saves'});
      assert(duty.projectRef.endsWith(`#/${(job*2+branch)*4+i}`));
      assert.equal(duty.mode,'continuous');
      assert.equal(duty.score,null);
      assert.equal(duty.rankEligible,false);
      assert.equal(duty.attachment.fullCard,false);
      assert.equal(duty.attachment.combatTurnsExecuted,false);
      assert.equal(duty.attachment.preparation.changes,0);
      assert(duty.attachment.preparation.ordinary.includes('Bless'));
      assert.equal(duty.attachment.freezeAt,job===3?0:6);
      assert(events(duty).some(e=>e.type==='world' && e.actionId===terminal(duty).actionId));
    }
    assert.equal(run.initiative.attachment.sourceSnapshot,run.saves.attachment.sourceSnapshot);
    assert.deepEqual(run.initiative.attachment.members,run.saves.attachment.members);
    assert.deepEqual(terminal(run.saves).rolls.map(r=>r.id),crew);
    assert.equal(terminal(run.saves).required,branch?3:2);
    assert.equal(terminal(run.initiative).required,branch?3:2);
    assert.deepEqual(run.initiative.after,run.saves.before);
    const init=terminal(run.initiative);
    assert.equal(new Set(init.order).size,5);
    assert.deepEqual(init.ahead,init.order.slice(0,init.order.indexOf('rival')).filter(id=>crew.includes(id)));
    for(const r of init.rolls)assert.equal(r.total,r.face+r.mod-r.penalty);
    const saved=terminal(run.saves);
    assert(saved.hazard.projectRef.endsWith(`#/threats/${i}/0`));
    for(const r of saved.rolls){
      assert.equal(r.total,r.face+r.mod-r.penalty+(r.benefit?.d4??0));
      assert.equal(r.passed,r.total>=saved.hazard.dc);
    }
  }
  assert.deepEqual(terminal(a.initiative),terminal(b.initiative));
  assert.equal(row(a.initiative,'runner').edge,tier===1?'normal':'advantage');
  assert.equal(row(a.saves,'runner').edge,'advantage');
  const paid=pays(a.saves);
  assert.equal(paid.length,1);
  assert.equal(paid[0].actorId,'keeper');
  assert.equal(paid[0].channel,'main');
  assert.equal(paid[0].payment.cost.spell,'Bless');
  assert.equal(paid[0].payment.cost.slotRank,1);
  const [before,after]=[paid[0].before.keeper.state,paid[0].after.keeper.state];
  assert.deepEqual(after.slots,before.slots.map((n,i)=>n-Number(i===0)));
  assert.equal(after.spent,before.spent+1);
  assert.equal(after.slotTurn,true);
  assert.deepEqual(after.inventory,before.inventory); // costly component not consumed
  assert.equal(pays(b.saves).length,0);
  assert.deepEqual(b.saves.before.slots,b.saves.after.slots);
  for(const id of crew){
    const yes=row(a.saves,id), no=row(b.saves,id);
    assert.deepEqual(yes.faces,no.faces);
    assert.equal(no.benefit,null);
    assert.equal(Boolean(yes.benefit),yes.distanceFromKeeper<=30);
    if(yes.benefit){
      assert.equal(yes.benefit.actionId,paid[0].actionId);
      assert(yes.benefit.d4>=1 && yes.benefit.d4<=4);
      assert.equal(yes.total-no.total,yes.benefit.d4);
    }
    altered ||= yes.passed && !no.passed;
  }
}
assert(altered,'paired real dice should witness at least one changed saving throw');
console.log('4 tiers × 2 coordinates: opposed initiative, named Dex saves and paired slot/coverage evidence');

const hidden=openFieldOrder({tier:1,branch:1,visibility:'concealed'});
const native=hidden.party.actors.map(m=>m.actor);
assert(native.every(a=>a instanceof Actor));
assert.equal(new Set(native).size,5);
const sheet=Object.fromEntries(hidden.party.actors.map(m=>[m.id,m.io.snapshot()]));
const hiddenInit=hidden.initiative();
assert(row(hiddenInit,'runner').surprised);
assert.equal(row(hiddenInit,'runner').edge,'disadvantage');
assert(!row(hiddenInit,'rival').surprised);
assert.throws(()=>hidden.initiative(),/started/);
const visible=hidden.assignSaves();
assert(!visible.observed.people.some(r=>['reader','rival'].includes(r.id)));
assert(!JSON.stringify(visible).match(/"(hazard|dc|seed|tier|branch|actionId|tieOrder)"/));
assert.equal(visible.stationReports.find(r=>r.id==='reader').visible,false);
assert.deepEqual(visible.attempts[0].targets,crew);
assert.throws(()=>hidden.cast({kind:'bless',targets:['runner','runner','watch']}),/visible/);
assert.throws(()=>hidden.cast({kind:'bless',targets:['rival','reader','watch']}),/visible/);
assert.throws(()=>hidden.session.quotes('keeper',{adapterId:'fieldorder-local',...visible.attempts[0]}),/attached/);
const cast=hidden.cast(visible.attempts[0]);
assert.throws(()=>hidden.cast(visible.attempts[0]),/visible/);
const hiddenSave=hidden.resolveSaves();
assert.equal(row(hiddenSave,'watch').distanceFromKeeper,30);
assert.equal(row(hiddenSave,'watch').benefit.actionId,cast);
assert.equal(row(hiddenSave,'reader').benefit.actionId,cast);
assert.deepEqual(hidden.party.actors.map(m=>m.actor),native);
for(const m of hidden.party.actors){
  assert(hidden.session.ownsActorIO(m.id,m.io));
  assert.deepEqual(hidden.party.rests.history(),[]);
  const now=m.io.snapshot();
  for(const key of ['prepared','arcanum','hp','used','hd','resources','inventory','reaction'])
    assert.deepEqual(now.state[key],sheet[m.id].state[key]);
  assert.equal(row(hiddenInit,m.id).mod,m.actor.p.stat[1]);
  if(crew.includes(m.id))assert.equal(row(hiddenSave,m.id).mod,m.actor.p.save[1]);
}
assert.throws(()=>hidden.resolveSaves(),/current/);
const wall=runFieldOrder({tier:1,branch:1,visibility:'screened'});
assert.equal(row(wall.saves,'reader').visibleToKeeper,false);
assert.equal(row(wall.saves,'reader').benefit,null);
assert(row(wall.saves,'watch').benefit);
const cancel=runFieldOrder({tier:2,branch:1,visibility:'concealed'});
assert.equal(row(cancel.initiative,'runner').edge,'normal');
assert.equal(row(cancel.initiative,'runner').adv.length,1);
assert.equal(row(cancel.initiative,'runner').dis.length,1);
const warned=runFieldOrder({tier:2,branch:1,visibility:'concealed',warned:true});
assert(!row(warned.initiative,'runner').surprised);
assert.equal(row(warned.initiative,'runner').edge,'advantage');
assert.equal(row(warned.initiative,'runner').faces[0],row(cancel.initiative,'runner').faces[0]);
console.log('distinct physical actors; hidden-but-reported, total cover, 30 ft, warned versus surprised, no spoof/replay');

// Deterministically discover a tie and compare the two declared DM decisions.
let witness;
for(let seed=0;seed<64 && !witness;seed++){
  const test=openFieldOrder({tier:1,branch:1,seed});
  const report=test.initiative();
  const tied=crew.filter(id=>row(report,id).total===row(report,'rival').total);
  if(tied.length)witness={seed,tied,report};
}
assert(witness,'no natural initiative tie in the fixed test range');
const second=openFieldOrder({tier:1,branch:1,seed:witness.seed,rivalFirst:false}).initiative();
assert.deepEqual(terminal(second).rolls,terminal(witness.report).rolls);
for(const id of witness.tied){
  assert(!terminal(witness.report).ahead.includes(id));
  assert(terminal(second).ahead.includes(id));
}

function member(f,id){return f.party.actors.find(m=>m.id===id).actor;}
const restrained=openFieldOrder({tier:2,branch:0});
member(restrained,'runner').special.restrained=true;
member(restrained,'reader').special.stunned=true;
member(restrained,'watch').exhaust=2;
const ri=restrained.initiative();
const v=restrained.assignSaves();
restrained.cast(v.attempts[0]);
const rs=restrained.resolveSaves();
assert.equal(row(rs,'runner').edge,'normal');
assert.equal(row(rs,'runner').adv.length,1);
assert.equal(row(rs,'runner').dis.length,1);
assert.equal(row(ri,'reader').canAct,false);
assert.equal(row(ri,'reader').edge,'disadvantage');
assert.equal(row(rs,'reader').passed,false);
assert(!Object.hasOwn(row(rs,'reader'),'faces'));
assert(!Object.hasOwn(row(rs,'reader'),'benefit'));
assert.equal(row(ri,'watch').penalty,4);
assert.equal(row(rs,'watch').penalty,4);
const disabled=openFieldOrder({tier:4,branch:0});
member(disabled,'runner').incapacitated=true;
const di=disabled.initiative();
assert.equal(row(di,'runner').edge,'normal');
assert(!row(di,'runner').canAct);
disabled.assignSaves();
const ds=disabled.resolveSaves();
assert.equal(row(ds,'runner').edge,'normal');
assert.deepEqual(row(ds,'runner').adv,[]);
assert(!Object.hasOwn(row(ds,'runner'),'notRolled'));
console.log('RAW ties, incapacitation versus automatic failure, restraint and exhaustion');

for(const options of [{delay:6},{amulet:false}]){
  const g=openFieldOrder({tier:3,branch:0,...options});
  g.initiative();
  assert.deepEqual(g.assignSaves().attempts,[]);
  assert.equal(pays(g.resolveSaves()).length,0);
}
const outOfTime=openFieldOrder({tier:3,branch:0,delay:8});
outOfTime.initiative();
const old=outOfTime.assignSaves().attempts[0];
outOfTime.session.advanceTo(8); // would finish exactly at the pulse
assert.throws(()=>outOfTime.cast(old),/visible/);
assert.equal(pays(outOfTime.resolveSaves()).length,0);

for(const mode of ['interrupted','dropped','expired']){
  const g=openFieldOrder({tier:3,branch:0,delay:mode==='expired'?66:7});
  g.initiative();
  const a=g.cast(g.assignSaves().attempts[0]);
  const keeper=member(g,'keeper');
  assert.equal(keeper.con,'Bless');
  if(mode==='interrupted'){
    g.session.advanceTo(7);
    assert(g.session.interrupt('keeper','fixture interrupts the cast','fixture:fieldorder-interrupt'));
    assert.equal(keeper.con,'');
  }
  if(mode==='dropped'){
    g.session.advanceTo(12);
    keeper.incapacitated=true;
  }
  const duty=g.resolveSaves();
  assert.equal(pays(duty).length,1);
  assert.equal(duty.after.slots[0],duty.before.slots[0]-1);
  assert(terminal(duty).rolls.every(r=>r.benefit===null));
  assert.equal(keeper.con,'');
  if(mode==='interrupted')assert(events(duty).some(e=>e.type==='interruption' && e.actionId===a));
  else assert(events(duty).some(e=>e.type==='completion' && e.actionId===a));
  if(mode==='expired')assert(events(duty).some(e=>e.type==='world' && e.declaration.kind==='expiry' && e.at===72));
}
const lasts=runFieldOrder({tier:3,branch:0,delay:65});
assert(terminal(lasts.saves).rolls.every(r=>r.benefit));
console.log('no component/no action window; same-time cutoff; paid interruption, concentration loss and exact expiry');
