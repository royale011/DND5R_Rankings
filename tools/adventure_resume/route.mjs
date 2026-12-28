// Only the agreed march between the already cleared outpost and the
// barracks. Never hand a controller a second route's state or actions.
import assert from 'node:assert/strict';
import {roots,save} from './rewind.mjs';
import {identity, stamp} from './identity.mjs';

let active;
export function startRoute(which,policy,ability) {
  active={which,policy,ability,receipt:null,prefix:null};
}
export function endRoute() {
  const old=active;
  active=null;
  return old;
}
function live(encode,opts,progress) {
  const parts=roots();
  const session=parts.find(([name])=>name==='session')[1];
  const history=session[13];
  assert(Array.isArray(history)&&history.at(-1)?.id==='e'+history.length);
  // Events are append-only. The engine only uses the existing length for
  // numbering. Reports will receive their own full prefix separately.
  session[13]=history.length;
  const state=encode([active.policy,active.ability(),opts,progress,parts]);
  return {state,events:history.slice(),parts};
}
function compare(a,b) {
  let found=0;
  while(found<a.length&&a[found]===b[found])++found;
  return [found,a.slice(Math.max(0,found-75),found+95),b.slice(Math.max(0,found-75),found+95)];
}
export function passage(march,opts){
  if(!active)return march(false);
  assert.equal(active.receipt,null,'unexpected second march');
  const {which}=active;
  if(which==='plain'||which==='early')return march(which==='early');
  const encode=identity();
  const checkpoint=save();
  const reverse=which==='reverse';
  const before=active.ability();
  const a=live(encode,opts,march(!reverse));
  assert.deepEqual(active.ability(),before,'additional choice in transit');
  checkpoint.rewind();
  const step=march(reverse);
  const b=live(encode,opts,step);
  assert.deepEqual(active.ability(),before,'additional choice in transit');
  const same=a.state===b.state;
  const proof=x=>stamp(JSON.stringify(x.events));
  const old=proof(a),current=proof(b);
  active.receipt={same,distinct:old!==current,n:a.events.length,m:b.events.length,a:stamp(a.state),b:stamp(b.state),old,current};
  if (!same&&process.env.REJOIN_DEBUG) console.error(JSON.stringify(compare(a.state,b.state)));
  if(same)active.prefix=a.events;
  return step;
}
