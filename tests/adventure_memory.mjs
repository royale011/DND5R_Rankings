import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {readFileSync} from 'node:fs';
const [dir]=process.argv.slice(2);
const {openMemoryScene}=await import(pathToFileURL(`${dir}/memory.mjs`));
const {native}=JSON.parse(readFileSync(`${dir}/memory.json`));
const {Dice}=await import(new URL(`../${native}/adventure/native.mjs`,pathToFileURL(`${dir}/memory.mjs`)));
const fog=r=>r.known('city-witness').facts;
const decline=r=>{assert.deepEqual(r.session.assessment().executionFaults,[]);return r.session.audit().find(e=>e.adapterId==='fog-ended'&&e.type==='world');};
function lost(opts={}){
  const r=openMemoryScene({seed:1,...opts});r.session.advanceTo(10);
  const original=fog(r);assert.equal(original.length,1);assert.equal(original[0].value,true);
  r.session.advanceTo(300);
  assert.deepEqual(fog(r),[]);
  assert.equal(decline(r).information[0].face,new Dice(1).die(20));
  assert.equal(decline(r).information[0].dc,16);
  assert.ok(r.known('Ahn-Jun').facts.length,'source-protected magistrate keeps the observation');
  return {r,original};
}
const normal=openMemoryScene(),unselected=openMemoryScene({selected:false});
assert.deepEqual(normal.view(),unselected.view(),'private target choice is not a preparation hint');
unselected.session.advanceTo(300);assert.equal(fog(unselected).length,1);assert.equal(decline(unselected).information[0].face,null);
const goodSeed=Array.from({length:100},(_,i)=>i+1).find(seed=>new Dice(seed).die(20)>=16);
assert.ok(goodSeed);const saved=openMemoryScene({seed:goodSeed});saved.session.advanceTo(300);
assert.equal(decline(saved).information[0].failed,false);assert.equal(fog(saved).length,1);
for(const [level,spell] of [[6,'Remove Curse'],[9,'Greater Restoration']]){
  const {r,original}=lost({level}),m=r.party.actors[0],actor=m.actor,io=m.io;
  const event=r.prepare(spell);
  assert.equal(event.at,29100);assert.equal(event.recoveryEvidence.method,'Actor.rest');
  assert.equal(r.party.actors[0].actor,actor);assert.equal(r.party.actors[0].io,io);
  assert.deepEqual(fog(r),[],'rest and preparation do not remove a source curse');
  assert.ok(m.access().prepared.includes(spell));
  const slots=actor.slots.slice(),dust=r.dust(),own=r.view();
  const d=own.attempts.find(d=>d.spell===spell&&d.target==='city-witness');assert.ok(d);
  const [quote]=r.session.quotes('cleric',d);
  assert.equal(quote.cost.slotRank,level===6?3:5);assert.equal(quote.duration,6);
  assert.deepEqual(r.view(),own,'preview does not spend or restore');
  const id=r.cast(spell);
  const completion=r.session.audit().find(e=>e.actionId===id&&e.type==='completion');
  assert.ok(completion.payment.paid);assert.equal(completion.at,event.at+6);
  assert.equal(actor.slots[quote.cost.slotRank-1],slots[quote.cost.slotRank-1]-1);
  assert.equal(r.dust(),dust-Number(spell==='Greater Restoration'));
  assert.deepEqual(fog(r),original);
  assert.deepEqual(r.known('cleric').facts,[],'restored witness has not yet reported to the caster');
  assert.equal(r.memory.accept({id:'invented',actor:'city-witness',kind:'restore',curse:'Dae Won-Ha:Faded Memories',sourceRef:'forged',at:r.session.now}).status,'rejected');
  assert.deepEqual(r.session.assessment().executionFaults,[]);assert.equal(r.rankEligible,false);
}
{
  const {r}=lost({level:9,dust:0});r.prepare('Greater Restoration');
  const slots=r.party.actors[0].actor.slots.slice();
  assert.ok(!r.view().attempts.some(d=>d.spell==='Greater Restoration'));
  assert.throws(()=>r.cast('Greater Restoration'),/no current source remedy/);
  assert.deepEqual(r.party.actors[0].actor.slots,slots);assert.deepEqual(fog(r),[]);
}
{
  const {r}=lost(),m=r.party.actors[0];r.prepare('Remove Curse');
  const d=r.view().attempts.find(d=>d.spell==='Remove Curse'&&d.target==='city-witness');
  const [q]=r.session.quotes('cleric',d),slots=m.actor.slots.slice();r.session.start(q);
  m.actor.incapacitated=true;r.session.advanceTo(q.at+6);
  assert.deepEqual(fog(r),[]);assert.equal(m.actor.slots[2],slots[2]-1,'interruption preserves a legitimately paid slot');
  assert.ok(!r.session.audit().some(e=>e.adapterId===d.adapterId&&e.type==='completion'));
}
{
  const {r}=lost({distance:10});r.prepare('Remove Curse');
  const slots=r.party.actors[0].actor.slots.slice();
  assert.throws(()=>r.cast('Remove Curse'),/no current source remedy/);
  assert.deepEqual(r.party.actors[0].actor.slots,slots);assert.deepEqual(fog(r),[]);
}
{
  const {r}=lost();r.prepare('Remove Curse');
  r.party.rests.begin('cleric','short');assert.ok(!r.view().attempts.some(d=>d.spell==='Remove Curse'));
  r.party.rests.abandon('cleric');
  const d=r.view().attempts.find(d=>d.spell==='Remove Curse');const [q]=r.session.quotes('cleric',d);
  r.session.start(q);assert.throws(()=>r.party.rests.begin('cleric','short'),/rest overlaps/);
  r.session.advanceTo(q.at+6);
}
console.log('Actual source fog save, unaffected/protected witnesses, real long rest/preparation, native slot/component payment, interrupted restoration, and no automatic testimony delivery.');
