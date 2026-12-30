// The printed combat space and the local model of solid cover are distinct.
// A body that was already down supplies a surface, not a prison for a passer.
import {distance,EPS} from './steading_geometry.mjs';
import assert from 'node:assert/strict';
const width=o=>o.bodyWidth??(o.size==='H'?6:o.size==='L'?4.5:2.5);
function remains(bodies,mover){
  return bodies.filter(t=>mover!==t && t.actor?.dead && t.actor.prone &&
    Math.abs(mover.xy[2]-t.xy[2])<EPS);
}
export function over(xy,t){
  return [0,1].every(i=>Math.abs(t.xy[i]-xy[i])<width(t)/2-EPS);
}
export function intersectsCore(r,xy,t){
  return [0,1].every(i=>Math.abs(t.xy[i]-xy[i])<(width(t)+width(r))/2-EPS);
}
export function earlierBody(r,xy,bodies) {
  return remains(bodies,r).find(t=>over(xy,t));
}
export function surface(r,bodies,policy,log,at){
  const old=r.restingOn;
  const atPoint=earlierBody(r,r.xy,bodies);
  r.restingOn=atPoint?.id??null;
  const z=atPoint?1+(atPoint.surface??0):0;
  r.surface=policy==='legacy'?0:z;
  if(old!==r.restingOn&&(old||atPoint))log.push({
    kind:'step',at,id:r.id,xy:r.xy.slice(),from:old??null,on:r.restingOn,z:r.surface,
    point:atPoint?.xy.slice()??null,dead:atPoint?.actor.dead??null,canStand:!r.actor.dead
  });
}
export function stopBefore(r,to,q,observed,at,log){
  // A voluntary final approach. Don't stop in the solid footprint. Through
  // movement remains possible. The cost of debris is unchanged.
  const contact=remains(observed,r).find(t=>intersectsCore(r,to,t)&&
    !intersectsCore(r,r.xy,t)&&intersectsCore(r,q,t));
  if(!contact)return false;
  assert.ok(distance(r.xy,q)<=.5+EPS);
  log.push({kind:'edge',at,id:r.id,xy:r.xy.slice(),to:to.slice(),next:q.slice(),
    obstacle:contact.id,point:contact.xy.slice()});
  return true;
}
