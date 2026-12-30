// The session owns roll addresses. Its policy can observe the consequence, never the address book.
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';

export function taskRolls(seed) {
  assert.ok(Number.isSafeInteger(seed));
  const journal=[], attempts=new Map();
  let appeal=null;
  function reserve(face){
    assert.ok(appeal===null && Number.isInteger(face) && face>0 && face<=20);
    appeal=face;
  }
  function event(actor,action,target){
    const address=[actor,action,target];
    assert.ok(address.every(x=>typeof x==='string'&&x.length>0));
    const tag=JSON.stringify(address);
    const count=1+(attempts.get(tag)??0);
    attempts.set(tag,count);
    let index=0;
    function die(sides) {
      assert.ok(Number.isSafeInteger(sides)&&sides>=2&&sides<=10000);
      const slot=index++;
      // No roll can displace the first check in the agreed reference slot.
      if(actor==='warlock' && action==='rally' && target==='passersby' && count===1 && slot===0) {
        assert.ok(appeal!==null && sides===20);
        journal.push([...address,count,slot,sides,appeal,'reserved']);
        return appeal;
      }
      for(let retry=0;retry<64;retry++){
        const key=['respite/v1',seed,...address,count,slot,sides,retry];
        const word=createHash('sha256').update(JSON.stringify(key)).digest().readUInt32BE();
        if(word>=2**32-2**32%sides)continue;
        const face=1+word%sides;
        journal.push([...address,count,slot,sides,face,retry]);
        return face;
      }
      throw Error('out of uniform samples');
    }
    return Object.freeze({die,sum(n,s){let v=0;for(let i=0;i<n;i++)v+=die(s);return v;},
      test:(dc,mod=0)=>die(20)+mod>=dc,uniform:()=>{throw Error('unreviewed continuous roll')}});
  }
  return Object.freeze({reserve,event,proof:()=>[appeal,structuredClone(journal)]});
}
