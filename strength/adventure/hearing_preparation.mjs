import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
import {join} from 'node:path';
const [directory,count]=process.argv.slice(2);
const load=file=>import(pathToFileURL(join(directory,file+'.mjs')));
const {openMemoryHearing,times,people}=await load('memory_hearing');
const {walk,has}=await load('memory_hearing_policy');
const witness=people.proprietor;
function run(seed,mode){
  const s=openMemoryHearing({level:6,seed}),m=s.party.actors[0];
  const access=()=>m.access().ordinaryPrepared;
  const old=access();
  const learned=()=>s.known('cleric').facts.filter(q=>q.predicate==='fog-account'&&q.subject===witness).length;
  const ask=()=>s.execute('ask-about-fog',d=>d.target===witness);
  const prepared=()=>m.access().prepared.includes("Remove Curse");
  assert(!prepared()&&old.includes('Command'));
  walk(s,'tea','baduk');
  s.execute('wait-for-baduk');
  s.execute('ask-nobles');
  walk(s,'tea');
  s.session.advanceTo(times.dusk);
  ask();
  const heard=learned();
  assert.equal(heard,1);
  s.session.advanceTo(times.fade);
  // Only a direct first-hand contrast can prompt this choice.
  if(mode!=='unobserved')ask();
  const discrepancy=mode!=='unobserved'&&learned()===heard;
  const change=mode==='respond'&&discrepancy;
  const from=s.session.now;
  if(change){
    const replacement=old.map(x=>x==='Command'?'Remove Curse':x);
    assert.throws(()=>s.rest('short',replacement),/long/);
    const receipt=s.rest('long',replacement);
    assert.equal(receipt.recoveryEvidence.method,'Actor.rest');
  }else s.rest('long');
  assert.equal(s.session.now-from,8*3600);
  assert.equal(access().length,old.length);
  assert.equal(prepared(),change);
  const initial=m.actor.slots[2];
  const before=learned();
  if(change){
    assert(has(s,'memory:Remove Curse',x=>x.target===witness&&x.route==='slot'));
    s.cast('Remove Curse',witness,'slot');
    assert.equal(learned(),before);
  }
  const paid=initial-m.actor.slots[2];
  assert.equal(paid,+change);
  ask();
  const again=learned()>before;
  // The older memory is independent of the fog. Actually report it.
  s.execute('ask-proprietor');
  walk(s,'seat','annex');
  s.execute('report-history',d=>d.origin==='phoenix');
  s.session.advanceTo(times.end);
  const o=s.result();
  assert.deepEqual(o.executionFaults,[]);
  const parts=Object.fromEntries(o.parts.map(p=>[p.id,p.value]));
  assert.equal(parts.witnesses,.5);
  assert.equal(parts.correction,false);
  return {seed,mode,discrepancy:+discrepancy,changed:+change,paid,again:+again,firstContact:from,history:parts.witnesses,rankEligible:false};
}
for (let i=0;i<Number(count);i++){
  const rows=['unobserved','observe','respond'].map(mode=>run(49010800+i,mode));
  assert.equal(rows[1].discrepancy,rows[2].discrepancy);
  assert.equal(rows[1].firstContact,rows[2].firstContact);
  assert.equal(rows[0].again,rows[1].again);
  assert.equal(rows[2].again,1);
  for(const row of rows)console.log(JSON.stringify(row));
}
