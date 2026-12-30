import test from 'node:test';
import assert from 'node:assert/strict';
import * as board from '../strength/adventure/picket_board.mjs';
import {intention,chooseMark} from '../strength/adventure/picket_policy.mjs';

const ok={style:'routine',ready:3,wounded:1,alliesDown:false,hostiles:2,threatened:true,
  runner:false,trail:false,licensed:false,round:3};
const chase={...ok,hostiles:0,threatened:false,trail:true};
test('Control requires a real advantage, a first reply does not commit the party',()=>{
  assert.equal(intention(ok),'secure');
  assert.equal(intention({...ok,hostiles:3}),'leave');
  assert.equal(intention({...ok,wounded:2}),'leave');
  assert.equal(intention({...ok,hostiles:3,round:2}),'screen');
  assert.equal(intention({...ok,hostiles:0}),'occupy');
});
test('Seeing a sentry flee suffices, the unseen goal has no effect',()=>{
  assert.equal(intention(chase),'mouth');
  for(const knows of [true,false]){
    assert.equal(intention({...chase,wolves:knows,alert:knows,points:75}),'mouth');
    assert.equal(intention({...ok,wolves:knows,alert:knows,points:75}),'secure');
  }
  assert.equal(intention({...chase,style:'press'}),'steps');
  assert.equal(intention({...chase,alliesDown:true}),'care');
  assert.equal(intention({...ok,alliesDown:true,runner:true}),'protect');
  assert.equal(intention({...chase,wounded:2}),'hold');
  assert.equal(intention({...ok,wounded:2,runner:true}),'shoot');
});
test('Ties and the visible officer control',()=>{
  const a={id:'a',range:15},b={...a,id:'b',officer:true};
  assert.deepEqual(chooseMark([a,b],false),['a','b']);
  assert.deepEqual(chooseMark([a,b],true),['b']);
  assert.deepEqual(chooseMark([{...a,running:true},b],true),['a']);
});
test('Doorway excludes the diagonal shortcut, pays terrain and needs light',()=>{
  const step=(start,end,opts={})=>board.walk({grid:'square',start,budget:60,occupied:[],blocked:[],goal:p=>p.join()===end.join(),...opts});
  assert.equal(step([12,11],[13,10]).need,10);
  assert.equal(step([11,12],[11,13]).paid,10);
  assert.equal(step([11,12],[11,13],{costly:false}).paid,5);
  assert.equal(step([12,11],[13,10],{blocked:[[13,11]]}).need,null);
  assert.equal(step([12,11],[13,10],{occupied:[[13,11]],budget:5}).paid,0);
  assert.ok(!board.line([10,12],[14,11],true));
  assert.ok(!board.line([12,11],[14,11],false));
  assert.ok(board.line([12,11],[14,11],true));
});
test('One ruler per replay and one budget through Dash',()=>{
  assert.equal(board.range('square',[10,12],[16,16]),30);
  assert.equal(board.range('alternating',[10,12],[16,16]),40);
  const run=(start,grid,budget)=>board.walk({start,grid,budget,occupied:[],blocked:[],
    goal:p=>board.inside(p)==='kennel'&&board.range(grid,p,[15,10])===5});
  for(const g of ['square','alternating']){
    for(const start of [[12,14],[13,15]]){
      const a=run(start,g,30),b=run(start,g,60);
      assert.equal(a.need,b.need);
      assert.ok(a.paid<=30&&b.paid<=60);
      assert.deepEqual(b.path.slice(0,a.path.length),a.path);
      assert.ok(b.path.some(x=>board.stairs(x.point)));
    }
  }
});
