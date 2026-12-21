// The zero of this clock is the ambush, 13:00 after four hours of today's travel.
// The 06:00 to 19:00 daylight window is a disclosed parameter, not a time limit.
import assert from 'node:assert/strict';
export const H=3600, DAY=24*H, OPEN=17*H, LOAD=600;
export function shop(now,daylight=13*H) {
  assert.ok(Number.isSafeInteger(now)&&now>=0&&daylight>=LOAD&&daylight<DAY);
  const phase=(now+7*H)%DAY;
  return phase+LOAD<=daylight?now:now+DAY-phase;
}
export function camp(now,last) {
  assert.ok(Number.isSafeInteger(now)&&Number.isSafeInteger(last)&&last<=now);
  return Math.max(now,last+16*H);
}
export function itinerary(name,from,to,delivered,guarded) {
  assert.ok(['deliver','pursue'].includes(name));
  if(from==='approach')return to==='junction';
  if(to!=='village'||from!=='junction'||delivered)return false;
  return name==='deliver'?!guarded:guarded;
}
export function weigh(lb){
  // Two MPMM oxen. Huge for carrying. Ch. 1 assigns the whole load
  // unchanged. No 200 lb cargo copied from the two-cart fixture.
  const draft=2*18*15*4*5, wagon=400;
  assert.ok(Number.isSafeInteger(lb)&&lb>0);
  return {draft,wagon,lb,legal:wagon+lb<=draft};
}
export function shift(when,delayed,reported){
  // A missed check-in is a sensitivity test. It provides vigilance only.
  return reported?'report':delayed&&when>=OPEN?'overdue':'routine';
}
