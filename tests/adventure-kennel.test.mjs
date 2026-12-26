import assert from 'node:assert/strict';
import test from 'node:test';
import {facts,goaded,chain,turnClock,choose} from '../strength/adventure/kennel_rules.mjs';

test('Membership never invents a personal keeper',()=>{
  const killed={victim:'watch-b',witnessed:true,down:true,shot:true};
  assert.equal(goaded(facts('ordinary'),killed),false);
  assert.equal(goaded(facts('keeperA'),killed),false);
  assert.equal(goaded(facts('keeperB'),killed),true);
  assert.equal(goaded(facts('bond'),{...killed,witnessed:false}),false);
  assert.equal(goaded(facts('bond'),{...killed,down:false}),false);
  assert.equal(goaded(facts('fire'),{...killed,down:false}),true);
  assert.equal(goaded(facts('literal'),killed),false);
  assert.equal(facts('literal').attackVisitors,true);
  assert.throws(()=>facts('choose-after-the-fact'));
});
test('A single pack check preserves partial progress and never frees on its own first success',()=>{
  let first=0,second=0;
  for(let n=1;n<=20;n++){
    const a=chain({loose:false,roll:n}),b=chain({loose:true,roll:n});
    assert.ok(!a.free&&b.loose);
    first+=Number(a.pass);second+=Number(b.free);
  }
  assert.equal(first,7);assert.equal(second,12);
  assert.throws(()=>chain({loose:false,roll:21}));
});
test('The group can slot in anywhere without moving a prior combatant',()=>{
  for(let n=0;n<=6;n++){
    const order=[0,1,3,16,17,18];order.splice(n,0,19,20,21);
    const clock=turnClock();
    for(let round=1;round<=4;round++){
      const points=order.map(index=>clock({index,round,count:9}));
      assert.deepEqual(points.filter((a,i)=>order[i]<19),[0,1,2,3,4,5]);
      assert.equal(new Set(points.slice(n,n+3)).size,1);
      assert.ok(points.every((v,i)=>!i||points[i-1]<=v));
    }
  }
});
test('No unseen alarm, no remote response, no retroactive calming',()=>{
  const clean={wounded:false,canSee:false,free:false,alarm:false,corner:true,calm:false,
    canCalm:true,withdraw:false,holdLine:false};
  assert.equal(choose({...clean,keeper:'watch-a',future:4}),'continue');
  assert.equal(choose({...clean,alarm:true}),'step-away');
  assert.equal(choose({...clean,alarm:true,wounded:true}),'continue');
  const alert={...clean,free:true,canSee:true,calm:true};
  assert.equal(choose(alert),'calm');
  assert.equal(choose({...alert,canCalm:false}),'defend');
  assert.equal(choose({...alert,canCalm:false,withdraw:true}),'leave');
});
