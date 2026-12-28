// Reuse the queue computation between identical *responses*. No destination,
// live occupant or pass permission is inferred from another opening.
import assert from 'node:assert/strict';
import {count,check} from './pool.mjs';
let roots=new Map(), nodes=0;
const ceiling=160000;
export function predict(start,parity,rule,goal,free,search) {
  if((rule!=='square'&&rule!=='alternating')||(parity!==0&&parity!==1))return search(goal,free);
  if(![start.x,start.y,start.w,parity].every(Number.isSafeInteger))return search(goal,free);
  if(nodes>ceiling){roots=new Map();nodes=0;}
  const name=[rule,start.x,start.y,start.w,parity].join('/');
  let current=roots.get(name);
  if(!current){current={};roots.set(name,current);}
  const actions=[goal,free],answer=[];
  // Only the initial call takes the complete start object. Each subsequent
  // point in this particular queue is an ordered x/y/w record.
  while(current?.test!==undefined){
    const p=answer.length?{x:current.x,y:current.y,w:start.w}:start;
    const bit=+!!actions[current.test](p);
    answer.push(bit);
    current=current[bit]??=(nodes++,{});
  }
  const solved=current?.done===true;
  if(solved)count('queueHit');
  if(solved&&!check)return current.result?{...current.result}:null;
  let i=0;
  let entry=roots.get(name);
  const prefix=answer.length;
  function query(test,p) {
    let bit;
    if(i<prefix){
      bit=answer[i];
      if(check)assert.deepEqual([entry.test,entry.x,entry.y,start.w],[test,p.x,p.y,p.w]);
    }else{
      bit=+!!actions[test](p);
      if(nodes>=ceiling)entry=null;
      if(entry){
        entry.test=test;entry.x=p.x;entry.y=p.y;
        entry[bit]={};nodes++;
      }
    }
    i++;
    if(entry)entry=entry[bit];
    return !!bit;
  }
  const fresh=search(p=>query(0,p),p=>query(1,p));
  if(solved){
    assert.equal(i,prefix);
    assert.deepEqual(fresh,current.result);
  }else{
    count('queueMiss');
    if(entry){
      entry.done=true;
      entry.result=fresh?{...fresh}:null;
    }
  }
  return fresh;
}
