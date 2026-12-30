// A completed activation has already used the only charge. There is no d20
// for automatic failure, and choosing legendary resistance costs no reaction.
import assert from 'node:assert/strict';

export function resolve({hp,remaining,usesLeft,policy,id,save,dc=20,bonus}) {
  assert.ok(Number.isSafeInteger(hp)&&hp>0&&Number.isSafeInteger(remaining)&&remaining>=0);
  assert.ok(usesLeft===0 && ['strict','chapter'].includes(policy));
  const threshold=hp<=50;
  const face=threshold?null:save();
  assert.ok(threshold || Number.isInteger(face)&&face>=1&&face<=20);
  const total=threshold?null:face+bonus;
  const fail=threshold || total<dc;
  const spend=fail && remaining>0 && !(policy==='chapter' && threshold);
  const outcome=threshold&&(!spend||policy==='chapter')?'ritual-ended':
    !fail?'saved':spend?'legendary-resistance':'temporary-exile';
  return {id,hp,dc,bonus,face,total,automaticFailure:threshold,
    before:remaining,spend,outcome,policy};
}
