// A separate address for each action, attack and die. The comparison
// consumes and logs the original die as well, never picking the better roll.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';

let current;
export function begin(seed,mode){
  assert.ok(Number.isSafeInteger(seed)&&['observe','event','fixedInit'].includes(mode));
  current={seed,mode,streams:new Map(),length:new Map(),counts:new Map(),rows:[]};
}
export function receipt(){return current.rows;}
export function register(day,ids){
  current.streams.set(day.r,'shared');
  day.rd.forEach((die,i)=>{
    assert.ok(!current.streams.has(die));current.streams.set(die,ids[i]);
  });
}
export function labelled(source,area,round,owner,what,target='',part=0){
  const c=current;
  const stream=c.streams.get(source);
  assert.ok(stream&&area&&owner&&what&&Number.isSafeInteger(round));
  const next=sides=>{
    const index=(c.length.get(stream)??0)+1;
    c.length.set(stream,index);
    const state=source.x>>>0;
    const prior=source.die(sides);
    const address=[area,round,owner,what,target,part,sides];
    const code=JSON.stringify(address), ordinal=1+(c.counts.get(code)??0);
    c.counts.set(code,ordinal);
    const fixed=c.mode==='observe'||(c.mode==='fixedInit'&&area==='road'&&what==='initiative');
    const value=fixed?prior:face(c.seed,sides,'one-a',...address,ordinal);
    c.rows.push([stream,index,state,source.x>>>0,prior,value,...address,ordinal]);
    return value;
  };
  return {die:next,sum:(count,sides)=>{
      assert.ok(Number.isSafeInteger(count)&&count>=0);
      let n=0;for(let k=0;k<count;k++)n+=next(sides);
      return n;
    }};
}
