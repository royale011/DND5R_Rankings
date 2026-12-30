// Focused rule edges; the cold tests also exercise the native Actor and Session.
import assert from 'node:assert/strict';
import {GREATER, INVISIBILITY, PRAYER, concentrationOf, prayerHistory, prayerBenefit} from '../strength/adventure/preparation_services.mjs';

const caster={hp:20,con:''};
const state=concentrationOf(caster);
for(const trigger of ['attack-roll','damage-dealt','cast']) {
  for(const spell of [INVISIBILITY,GREATER]) {
    state.start(spell);
    assert.equal(state.finish(spell,'target',6),spell===GREATER?66:3606);
    assert.equal(state.invisible('other',12),false);
    state.targetActed('other',12,trigger);
    assert.equal(state.invisible('target',12),true);
    state.targetActed('target',12,trigger);
    assert.equal(state.invisible('target',12),spell===GREATER);
  }
}
state.start(PRAYER); // replacement occurs immediately, not after 10 minutes
assert.equal(state.invisible('target',12),false);
assert.equal(state.maintains(PRAYER),true);
state.start(GREATER);
state.finish(GREATER,'target',16);
caster.incapacitated=true;
assert.equal(state.invisible('target',17),false);
assert.equal(caster.con,'');

let now=0;
assert.throws(()=>prayerHistory({target:{lastLongRestFinished:-100}},()=>now),/explicit Prayer/);
assert.throws(()=>prayerHistory({target:{lastLongRestFinished:-100,lastAffectedAt:1}},()=>now),/explicit Prayer/);
const log=prayerHistory({target:{lastLongRestFinished:-100,lastAffectedAt:-50},
  other:{lastLongRestFinished:-40,lastAffectedAt:-50}},()=>now);
assert.equal(log.read('target').eligible,false);
assert.equal(log.read('other').eligible,true);
log.affected('other');
assert.throws(()=>log.affected('other'),/already affected/);
now=600;
log.observeRest({kind:'short-rest',completed:true,actorId:'target',at:now});
log.observeRest({kind:'long-rest',completed:false,actorId:'target',at:now});
assert.equal(log.read('target').eligible,false);

// A near-full target caps the spell's recovery, and doesn't waste a Hit Die.
const patient={p:{hp:30,cls:'Paladin',level:10,stat:[0,0,-2]},tab:{'Channel Divinity':2},hp:29,hd:10,channel:0};
const heal=(a,n)=>{const got=Math.min(n,a.p.hp-a.hp);a.hp+=got;return got;};
const upper={die(faces){assert.equal(faces,8);return 8;}};
const capped=prayerBenefit(patient,2,upper,heal);
assert.deepEqual(capped.rolls,[8,8]);
assert.equal(capped.hpRegained,1);
assert.equal(capped.hitDie,null);
assert.equal(patient.channel,1);
assert.equal(patient.hd,10);

patient.hp=5;
const dieSizes=[];
const result=prayerBenefit(patient,3,{die(faces){dieSizes.push(faces);return 1;}},heal);
assert.deepEqual(dieSizes,[8,8,8,10]);
assert.equal(result.hpRegained,3);
assert.equal(result.hitDie.hpRegained,1); // minimum 1 even with negative Con
assert.equal(patient.hp,9);
assert.equal(patient.hd,9);
assert.equal(patient.channel,2);
