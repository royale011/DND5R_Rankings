import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { recoveryBefore, decide } from '../strength/adventure/turn_response.mjs';

const healer = { standing:true, word:true, slots:1, sameSide:true, range:60, occupied:false };
const view = { lineup:[1,0,3,16,2], patient:3, healer, ready:[] };

test('the healer can intervene across the end of a round',()=>{
  assert.deepEqual(recoveryBefore(view.lineup,3,healer),{usable:true,timely:true});
  assert.equal(decide('timely',view),false);
  assert.equal(decide('always',view),true);
  const late={...view,lineup:[3,0,1,16,2]};
  assert.deepEqual(recoveryBefore(late.lineup,3,healer),{usable:true,timely:false});
  assert.equal(decide('later',late),false);
  assert.equal(decide('timely',late),true);
  assert.equal(decide('team',late),true);
  assert.equal(decide('team',{...late,ready:['wizard']}),false);
});
test('no forecast can spend unprepared, occupied or distant assistance',()=>{
  for (const item of [{standing:false},{word:false},{slots:0},{range:61},{sameSide:false},{occupied:true}]) {
    assert.deepEqual(recoveryBefore(view.lineup,3,{...healer,...item}),{usable:false,timely:false});
  }
  assert.equal(recoveryBefore(view.lineup,1,healer).usable,false);
  assert.throws(()=>recoveryBefore([16,3,1,2,2],3,healer));
  assert.throws(()=>decide('choose-by-score',view));
});
test('all rotations respect the same visible order after a bite',()=>{
  function *orders(all){
    if(!all.length)yield [];
    for(const item of all)for(const rest of orders(all.filter(x=>x!==item)))yield [item,...rest];
  }
  let count=0;
  for(const order of orders(view.lineup))for(const patient of [0,2,3]){
    const next=i=>(order.indexOf(i)-order.indexOf(16)+5)%5;
    assert.equal(recoveryBefore(order,patient,healer).timely,next(1)<next(patient));
    count++;
  }
  assert.equal(count,360);
});
test('decline only once, never after the actual turn or in a different encounter',async()=>{
  const dir=new URL('../strength/adventure/',import.meta.url);
  const text=(await Promise.all(['turn_tape.mjs','turn_delay.js.inc'].map(name=>readFile(new URL(name,dir),'utf8')))).join('\n');
  const book=await import('data:text/javascript;base64,'+Buffer.from(text).toString('base64'));
  const start=()=>{
    const day={party:Array.from({length:4},()=>({hp:3,slots:[1],failures:0,successes:0}))};
    book.enter(day,'h4');
    book.beginStep(day,20,{kind:'turn',round:1,index:16,ordinal:1});
    day.party[3].hp=0;
    book.recordHarm(day,3,'snake',3,5);
    book.finishStep(day,[],[],false);
    return day;
  };
  const act=(day,i,n)=>book.beginStep(day,20,{kind:'turn',round:1,index:i,ordinal:n});
  let day=start();
  act(day,1,2);
  for(const area of ['h2','rubble'])assert.equal(book.waitOne(day,3,area),false);
  assert.equal(book.waitOne(day,3,'snake'),true);
  assert.equal(book.waitOne(day,3,'snake'),false);
  assert.equal(book.exception(day).drop,0);
  day=start();
  act(day,3,2);book.started(day,3);book.settled(day,3);book.finishStep(day,[],[],false);
  act(day,1,3);
  assert.equal(book.waitOne(day,3,'snake'),false);
  book.finishStep(day,[],[],false);book.enter(day,'h8');act(day,1,0);
  assert.equal(book.waitOne(day,3,'h8'),false);
});
