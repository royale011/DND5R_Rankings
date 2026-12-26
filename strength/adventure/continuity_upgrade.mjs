// A new sheet is admissible only at a witnessed level boundary. The
// difference in maximum resources is not a refill of spent resources.
import assert from 'node:assert/strict';

export function capacity(before, oldMax, nextMax) {
  assert.ok([before,oldMax,nextMax].every(Number.isSafeInteger) && before>=0 && before<=oldMax && nextMax>=oldMax);
  return before+nextMax-oldMax;
}
export function promote(r,mode,party,inventory) {
  assert.ok(['current','wounds'].includes(mode));
  assert.ok(r.completed && r.origin==='4E-18' && r.after==='Carapace-Ridge' && r.secret &&
    Number.isSafeInteger(r.at)&&r.at>0 && r.armor>r.at+14400 && r.rankEligible===false);
  const entries=Object.keys(r.balances).sort();
  assert.deepEqual(entries,['Cleric','Fighter','Rogue','Wizard']);
  assert.deepEqual(party.actors.map(k=>k.id).sort(),entries);
  const changes=[];
  for(const {id,actor:a} of party.actors){
    const b=r.balances[id], prior=r.opening[id], kit=r.kit[id];
    assert.ok(b.level===18 && b.max===prior.max && a.p.level===19 &&
      b.hp>0 && !b.temporary && !b.fallen && !b.con && b.hp<=b.max);
    assert.ok(kit[0]==='Goggles of Night|XDMG' && inventory.inspect('goggles:'+id).uid===kit[0]);
    if(id==='Fighter'||id==='Rogue')assert.equal(inventory.inspect('rapier:'+id).uid,kit[1]);
    const newSpells=[...a.prepared].filter(x=>!b.prepared.includes(x));
    assert.deepEqual(newSpells,id==='Cleric'?['Earthquake']:id==='Wizard'?['Forcecage']:[]);
    assert.ok(b.prepared.every(x=>a.prepared.has(x)));
    assert.equal(b.slots.length,a.slots.length);
    const nextSlots=a.slots.map((x,i)=>capacity(b.slots[i],prior.slots[i],x));
    const hp=mode==='wounds'?capacity(b.hp,b.max,a.p.hp):b.hp;
    const hd=capacity(b.dice,prior.dice,a.hd);
    const wind=capacity(b.wind,prior.wind,a.wind);
    assert.ok(hd===b.dice+1 && b.used.length===0 && b.song===0 && !a.used.size);
    changes.push({id,hp,max:a.p.hp,hd,wind,nextSlots,newSpells});
  }
  for(const [i,{actor:a}] of party.actors.entries()){
    const x=changes[i];
    a.hp=x.hp;a.hd=x.hd;a.wind=x.wind;
    a.slots.splice(0,a.slots.length,...x.nextSlots);
  }
  return changes;
}
