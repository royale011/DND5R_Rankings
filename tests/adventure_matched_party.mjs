import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const {openMission,play}=await import(pathToFileURL(`${process.argv[2]}/matched_party.mjs`));
const m=openMission('Bard',55111), s=m.session;
assert.deepEqual(s.view('keeper').attempts,[]);
assert.deepEqual(s.view('receiver').attempts,[]);
assert.throws(()=>s.quotes('receiver',{adapterId:'courier',kind:'accept',sheet:'packet-a'}),/not currently offered/);
assert(m.step('focal')); // genuine paid cast but still no reading or movement
assert.equal(m.report().objective.value,false);
assert.deepEqual(s.view('focal').observation.facts,[]);
assert(m.step('focal'));
assert.equal(s.view('focal').observation.facts[0].mark,'Larch');
assert.deepEqual(s.view('keeper').observation.facts,[]);
assert.throws(()=>s.quotes('focal',{adapterId:'courier',kind:'request',mark:'Ash'}),/not currently offered/);
assert(m.step('focal'));
assert.throws(()=>s.quotes('keeper',{adapterId:'courier',kind:'release',sheet:'packet-b'}),/not currently offered/);
assert(m.step('keeper'));assert(m.step('focal'));
assert.equal(s.position('packet-a').at,'town');
assert.equal(m.report().objective.value,false); // actually there, not yet received
s.advanceTo(174);assert(m.step('receiver')); // exclusive deadline wins completion tie
const late=m.report();assert.equal(late.elapsed,180);
assert.equal(late.objective.value,false);assert.equal(late.original.holder,'focal');
assert.equal(late.trace.at(-1).event,'interruption');
assert.equal(late.slotsAfter[0]+1,late.slotsBefore[0]);
const f=openMission('Fighter',55112);assert(f.step('focal'));
assert.equal(f.report().check.total,3);assert.equal(f.report().blankSheets,0);
assert.deepEqual(f.session.view('focal').attempts,[]);
assert.deepEqual(play('Bard',55111),play('Bard',55111));
const early=play('Bard',55111,{deadline:120});
const informed=play('Bard',55111,{deadline:120,considerTime:true});
assert.equal(early.openingSlotRoute,'quoted');
assert.equal(early.objective.value,false);
assert.ok(early.cast);
assert.equal(informed.original.holder,'receiver');
assert.equal(informed.objective.value,true);
assert.equal(informed.cast,null);
assert.ok(informed.paperReceipt);
assert.deepEqual(early.slotsBefore,informed.slotsAfter);
assert.throws(()=>openMission('Bard',55111,{deadline:0}),/closing time/);
