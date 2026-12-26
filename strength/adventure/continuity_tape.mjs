// Address each action and draw, including native callbacks, independently.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';
export function tape(seed){
  const events=[],counts=new Map();
  let key=null;
  const api={
    turn:0,
    begin(...address){
      const name=JSON.stringify([api.turn,...address]);
      const n=counts.get(name)??0;
      counts.set(name,n+1);
      key=[api.turn,...address,n];
      events.push([key,[]]);
      return api;
    },
    die(sides){
      assert.ok(key,'unattributed native roll');
      const draws=events.at(-1)[1];
      const index=draws.filter(([kind])=>kind===sides).length;
      const value=face(seed,sides,'reseal-turn',...key,sides,index);
      draws.push([sides,value]);return value;
    },
    sum(n,sides){let k=0;while(n-->0)k+=api.die(sides);return k;},
    record:()=>structuredClone(events)
  };
  return api;
}
