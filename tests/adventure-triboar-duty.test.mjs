import test from 'node:test';
import assert from 'node:assert/strict';
import { mayPursue, mayStrikeInPassing, identify } from '../strength/adventure/raiders_orders.mjs';
import { makeOrder } from '../strength/adventure/raiders_initiative.mjs';
import { tieBreak } from '../strength/adventure/raiders_paths.mjs';

test('明确的追杀命令才会把逃离者变成移动目的地', () => {
  for (const objective of ['cover','raider','rider','magmin']) {
    assert.ok(mayPursue({objective,observed:'resisting'}));
    for(const job of ['civilian','uncommitted-mount']) {
      assert.equal(mayPursue({objective,observed:identify({job})}),false);
    }
  }
  assert.ok(mayPursue({objective:'hunt-residents',observed:'fleeing'}));
  assert.equal(mayPursue({objective:'hunt-residents',observed:'unknown'}),false);
  assert.equal(mayPursue({objective:'hunt-residents',observed:'unridden'}),false);
});

test('擦身而过要有攻击机会，不能再用已经支付的动作', () => {
  const witness={seen:true,standing:true,distance:5};
  const f={witness,role:'Orog',covering:false,mainSpent:false,overlap:false,defending:false};
  assert.ok(mayStrikeInPassing(f));
  for(const k of ['covering','mainSpent','overlap','defending']){
    assert.equal(mayStrikeInPassing({...f,[k]:true}),false);
  }
  for(const z of [{seen:false},{standing:false},{distance:10}]){
    assert.equal(mayStrikeInPassing({...f,witness:{...witness,...z}}),false);
  }
  for(const role of ['Orc','Magmin','Fire Giant'])assert.equal(mayStrikeInPassing({...f,role}),false);
});

test('每队只掷一次先攻，独立组和余下的骰序不动',()=>{
  const units=['north','north','south','south'].map((group,i)=>({kind:'Commoner',group,id:'civil-'+(i+1),m:{init:0},e:{}}));
  units.push({id:'orog-1',kind:'Orog',m:{init:1},e:{}});
  for(const [variant,expected,checks] of [
    ['individual',[1,2,3,4,6],5],['units',[1,1,3,3,6],3],['type',[1,1,1,1,6],2]
  ]){
    let n=0,calls=0;
    const die={die(s){calls++;assert.equal(s,20);return ++n;},uniform(){++n;return 0;}};
    const witnesses=[];
    const order=makeOrder(variant,units,witnesses);
    assert.deepEqual(units.map((_,i)=>order(i,die)),expected);
    assert.equal(n,5);
    assert.equal(checks,calls);
    assert.equal(witnesses.length,5);
  }
  for(const item of [{m:{init:1,initEdge:'adv'}},{e:{ownerPC:0}},{e:{controlledBy:1}}]){
    assert.throws(()=>makeOrder('units',[{...units[0],...item}],[])(0,{}));
  }
});

function route(style,overrides={}){
  const y=[-15,-20,-20,-15,-15,-10];
  const original=y.map((v,i)=>({p:[-30+i*5,v],cost:5}));
  return tieBreak({style,from:[-35,-10],original,prior:0,
     terrain:()=>({wall:false,busy:false,slow:false}),
     price:()=>[5,0],exposed:()=>false,
     passBy:([x,y])=>Math.max(Math.abs(x+10),Math.abs(y+20))<=5,...overrides});
}

test('同一落点可走直线，主动顺路接敌仍然要支付六格',()=>{
  const a=route('line'),b=route('sweep');
  assert.equal(a.paid,30);
  assert.equal(a.after,0);
  assert.equal(a.contact,false);
  assert.ok(b.contact);
  assert.equal(b.paid,a.paid);
  assert.deepEqual(b.way.at(-1),a.way.at(-1));
  assert.equal(b.way.length,6);
  assert.equal(route('line',{exposed:()=>true}),null);
});

test('转角、困难地形、下一次斜格价格不能在等价路线中凭空消失',()=>{
  const slow=route('line',{terrain:([x,y])=>({slow:x===-20&&y===-10}),price:(_,__,c,d)=>[d?10:5,c]});
  assert.ok(!slow.way.some(({p:[x,y]})=>x===-20&&y===-10));
  const blocked=route('line',{terrain:([x,y])=>({wall:x===-20&&y===-10})});
  assert.ok(!blocked.way.some(({p:[x,y]})=>x===-20&&y===-10));
  const alternating=(u,v,c)=>u[0]===v[0]||u[1]===v[1]?[5,c]:[5+5*c,1-c];
  const old=[{p:[5,0],cost:5},{p:[10,0],cost:5}];
  assert.equal(route('sweep',{original:old,from:[0,0],price:alternating,passBy:p=>p[1]===5}),null);
  assert.throws(()=>route('sweep',{price:alternating}));
});
