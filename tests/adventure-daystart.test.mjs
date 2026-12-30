import assert from 'node:assert/strict';
import {test} from 'node:test';
import {daybook,walk} from '../strength/adventure/daystart.mjs';
import {routes} from '../strength/adventure/daystart_route.mjs';

function setup(change={}){
  let clock=0;
  const pc={slots:[3,1]};
  const group={a:pc,b:{slots:[]}};
  const story=daybook({
    now:()=>clock,wait:s=>{clock+=s;},members:{a:()=>group.a,b:()=>group.b},
    snapshot:()=>pc.slots,evidence:{
      a:{source:'rest',eligible:true,completed:true,benefited:true,witness:'prior watch',...change},
      b:{source:'carry',witness:'same mission'}},
    stock:{key:{origin:'previous transfer',left:1,owner:'b'}}});
  return {story,group,setClock:v=>{clock=v;}};
}

test('unverified and failed rests cannot start a fresh day',()=>{
  for(const flag of ['eligible','completed','benefited','witness']){
    assert.throws(()=>setup({[flag]:false}));
  }
  assert.throws(()=>setup({source:'percentage'}));
});
test('stopping, restarting and changing objects require a new witness',()=>{
  const {story,group}=setup();
  group.a.slots[0]--;
  story.pass('overnight',64800);
  story.check('dawn');
  const r=story.close('continued');
  assert.deepEqual(r.states.start.state,[3,1]);
  assert.deepEqual(r.states.dawn,{at:64800,state:[2,1]});
  assert.throws(()=>story.pass('more',6));
  for(const edit of [s=>{s.a={...s.a};},s=>{s.a.slots=[3,1];}]){
    const next=setup();
    edit(next.group);assert.throws(()=>next.story.check('inner'));
  }
});
test('reject a second gate payment, a clock reversal or an overwritten handoff',()=>{
  const {story,setClock}=setup();
  assert.throws(()=>story.use('key','a','gate'));
  story.use('key','b','gate');
  assert.throws(()=>story.use('key','b','gate'));
  assert.throws(()=>story.check('start'));
  story.pass('search',6);setClock(0);
  assert.throws(()=>story.check('rest'));
});
test('the two safe legs of 6a fit even without a fly speed',()=>{
  for (const m of ['square','alternating']){
    assert.deepEqual(walk(m,routes.lower,60),{feet:55,moves:1});
    assert.deepEqual(walk(m,routes.upper,60),{feet:m==='square'?35:40,moves:1});
    assert.equal(walk(m,routes.lower,30).moves,2);
  }
  assert.throws(()=>walk('mixed',routes.upper));
});
test('each new turn resets the alternating count, never a bend in the same move',()=>{
  assert.deepEqual(walk('alternating',[['d',1],['s',1],['d',1]],30),{feet:20,moves:1});
  assert.deepEqual(walk('alternating',[['d',1],['s',1],['d',1]],10),{feet:15,moves:2});
});
