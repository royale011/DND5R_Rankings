// Scope: one fixed roster, data-only state, no inherited holders or spell rights.
import {deepStrictEqual} from 'node:assert/strict';
export const review=process.env.SIGHT_CHECK==='yes';
export const assertSnapshot=deepStrictEqual;
export function locked(x) {
  if(x===null||typeof x!=='object')return !['function','symbol'].includes(typeof x);
  const p=Object.getPrototypeOf(x);
  if(!Object.isFrozen(x)||p!==Object.prototype&&p!==Array.prototype&&p!==null||Object.getOwnPropertySymbols(x).length)return false;
  for(const k of Object.keys(x)){
    const v=Object.getOwnPropertyDescriptor(x,k);
    if(!Object.hasOwn(v,'value')||!locked(v.value))return false;
  }
  return true;
}
export function fixedNPC(r,source,reference){
  let prev=null,rev,hp,dead,stable,fail,success,unable;
  return ()=>{
    const ref=source();
    if(typeof ref!=='string')return reference();
    if(!prev||!Object.is(rev,r.rev)||!Object.is(hp,r.hp)||dead!==r.dead||stable!==r.stable||
       !Object.is(fail,r.failures)||!Object.is(success,r.successes)||unable!==r.incapacitated||
       !Object.is(prev.state.speed,r.speed)||!Object.is(prev.state.maxHp,r.maxHp)||ref!==prev.state.sourceRef){
      prev=reference();
      if(Object.keys(prev.state).length!==6||prev.state.sourceRef!==ref){const result=prev;prev=null;return result;}
      Object.freeze(prev.state);
      Object.freeze(prev);
      rev=r.rev;hp=r.hp;dead=r.dead;stable=r.stable;fail=r.failures;success=r.successes;unable=r.incapacitated;
    }
    if(review)deepStrictEqual(prev,reference());
    return prev;
  };
}
