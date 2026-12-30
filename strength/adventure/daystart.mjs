// One live party, one forward clock. All resource mutations happen in the
// caller's actual session. No checkpoint can serve as a fresh character sheet.
import assert from 'node:assert/strict';

export function daybook({now, wait, members, snapshot, evidence, stock}) {
  const ids = Object.keys(members);
  assert.ok(ids.length && ids.every(id => Object.hasOwn(evidence, id)));
  const objects = ids.map(id => members[id]());
  const wallets = objects.map(a => a.slots);
  assert.equal(new Set(objects).size, ids.length);
  assert.equal(new Set(wallets).size, ids.length);
  const journal = {start:now(), evidence:structuredClone(evidence), steps:[], states:{},
    stock:structuredClone(stock), used:[], status:'running'};
  for(const e of Object.values(evidence)){
    assert.ok(['rest','carry'].includes(e.source) && e.witness);
    if(e.source==='rest')assert.ok(e.eligible && e.completed && e.benefited);
  }
  for (const s of Object.values(journal.stock))
    assert.ok(s.origin && s.owner && ids.includes(s.owner) && Number.isSafeInteger(s.left) && s.left>=0);
  let at=now();
  function live(){
    assert.equal(journal.status,'running');
    assert.ok(Number.isSafeInteger(now()) && now()>=at);
    ids.forEach((id,i)=>{
      assert.equal(members[id](),objects[i]);
      assert.equal(objects[i].slots,wallets[i]);
    });
    at=now();
  }
  function mark(tag,detail={}){
    live();
    journal.steps.push([at,tag,structuredClone(detail)]);
  }
  function pass(tag,seconds,detail={}){
    live();
    const begin=at;
    assert.ok(Number.isSafeInteger(seconds) && seconds>0);
    wait(seconds);
    assert.equal(now(),begin+seconds);
    mark(tag,{...detail,seconds});
  }
  function use(id,owner,reason){
    live();
    const s=journal.stock[id];
    assert.ok(s && s.left>0 && s.owner===owner && reason);
    --s.left;
    journal.used.push([now(),id,owner,reason]);
  }
  function check(tag){
    live();
    assert.ok(!Object.hasOwn(journal.states,tag));
    journal.states[tag]={at,state:structuredClone(snapshot())};
  }
  function close(status){
    assert.ok(['continued','unresolved'].includes(status));
    check('handoff');
    journal.status=status;
    return structuredClone(journal);
  }
  check('start');
  return {mark,pass,use,check,close};
}

// A marked grid path, not distance to a destination through a wall. The
// alternating diagonal count resets at the start of each new move budget.
export function walk(mode,legs,budget=30) {
  assert.ok(['square','alternating'].includes(mode) && budget>=10);
  let feet=0, moves=1, spent=0, diag=0;
  for (const [kind,n] of legs) {
    assert.ok(['s','d'].includes(kind) && Number.isInteger(n) && n>0);
    for(let j=0;j<n;j++){
      const diagonal=kind==='d';
      let cost=diagonal && mode==='alternating' && diag%2 ? 10 : 5;
      if(spent+cost>budget){
        ++moves; spent=0;diag=0;cost=5;
      }
      if(diagonal)++diag;
      feet+=cost;spent+=cost;
    }
  }
  return {feet,moves};
}
