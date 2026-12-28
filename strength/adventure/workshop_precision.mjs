// A grant is explicit and scoped to a confirmed level-17 Battle Master.
// Bind one account per actor before any attack. Action Surge is still that turn.
import assert from 'node:assert/strict';

export function precisionPool({owner,level,choice,remaining,mode}){
  assert.equal(level,17);
  assert.equal(owner,'cleric'); // historical name of the replaced second seat
  assert([true,false].includes(choice));
  assert(Number.isSafeInteger(remaining)&&remaining>=0&&remaining<=6);
  assert(['free','reserve','paid'].includes(mode));
  let balance=remaining,last=-1,attack=-1,freeUsed=false;
  return Object.freeze({
    view:()=>({balance,freeUsed,last}),
    resolve({id,round,index,natural,miss,die}){
      assert.equal(id,owner);
      assert(Number.isSafeInteger(round)&&round>=0&&round>=last);
      assert(Number.isSafeInteger(index)&&index>=0&&index<6);
      assert(Number.isSafeInteger(natural)&&natural>=1&&natural<=20);
      assert(typeof miss==='boolean'&&typeof die==='function');
      if(round!==last){last=round;freeUsed=false;attack=-1;}
      assert(index>attack,'duplicate or reordered attack');
      attack=index;
      let size=0;
      if(choice&&miss&&natural!==1&&natural!==20){
        if(mode==='paid'&&balance>0)size=10;
        else if(!freeUsed)size=8;
        else if(mode!=='free'&&balance>0)size=10;
      }
      if(size===10)balance--;
      if(size===8)freeUsed=true;
      const add=size?die(size):0;
      assert(Number.isInteger(add)&&(!size||add>0&&add<=size));
      return {round,size,add,balance,freeUsed};
    }
  });
}
