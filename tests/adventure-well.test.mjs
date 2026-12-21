import {test} from 'node:test';
import assert from 'node:assert/strict';
import {span,approach,lastRung,grips,below,canSeeFall,upperThreat,freeHand,landing,avoid,split} from '../strength/adventure/well_rules.mjs';
import {register,begin,receipt,labelled} from '../strength/adventure/well_dice.mjs';

test('reach across the lip requires the actual opening, not a nearby wall',()=>{
  const state={ready:true,depth:5,above:false,exposed:true,lit:true,foe:true};
  assert.equal(lastRung(state),true);
  for(const change of [{depth:10},{ready:false},{lit:false},{foe:false},{above:true},{exposed:false}])
    assert.equal(lastRung({...state,...change}),false);
  assert.equal(upperThreat(state,[19,11],[19,11]),true);
  assert.equal(upperThreat(state,[20,11],[19,11]),false);
  assert.equal(upperThreat({...state,depth:10},[19,11],[19,11]),false);
  assert.ok(freeHand(false,true));
  assert.ok(!freeHand(true,true)&&!freeHand(false,false));
});
test('a final five feet costs ten feet even after a strike',()=>{
  assert.deepEqual(approach(15,30,0),{spent:20,left:10,end:5});
  assert.deepEqual(approach(20,30,0),{spent:30,left:0,end:5});
  assert.deepEqual(approach(30,30,15),{spent:10,left:5,end:25});
  assert.throws(()=>span(-5));assert.throws(()=>approach(0,30,0));
});
test('unconscious is not just prone, nor is a handhold a safety line',()=>{
  assert.equal(grips({hp:0,supported:true}),false);
  assert.equal(grips({hp:1,prone:true,supported:true}),true);
  assert.equal(grips({hp:1,prone:true,supported:false}),false);
  assert.equal(grips({hp:1,prone:false,supported:false}),true);
  assert.equal(grips({hp:0,secured:true}),true);
});
test('the short module mishap is distinct from a fall sustained during combat',()=>{
  assert.deepEqual([5,10,15,20,25,30].map(d=>landing(17,'rogue',d,false).faces.length),[2,2,1,1,0,0]);
  const fall=landing(13,'rogue',5,false);
  assert.equal(fall.height,25);assert.equal(fall.faces.length,2);
  assert.equal(landing(13,'rogue',5,false,true).faces.length,1);
  const paid=landing(13,'rogue',5,true);
  assert.equal(paid.amount,0);assert.equal(paid.raw,fall.raw);
});
test('check real intervening bodies in order, not party array order',()=>{
  const front={id:'rogue',depth:5,ready:true,awake:false};
  const back={id:'wizard',depth:15,ready:true,awake:true};
  const mid={id:'warlock',depth:10,ready:true,awake:true};
  const side=[{...mid,above:true},{...mid,ready:false},{...mid,foot:true}];
  assert.deepEqual(below([...side,back,front,mid],5),[mid,back]);
  assert.ok(canSeeFall(back,front,side,true,10));
  assert.ok(!canSeeFall(back,front,[mid],true,10));
  assert.ok(!canSeeFall(back,front,[],true,5));
  assert.ok(!canSeeFall(back,front,[],false,10));
  assert.ok(!canSeeFall({...back,awake:false},back,[],true,10));
});
test('one landing, DC 15, no extra damage from odd division',()=>{
  const face=avoid(1,'rogue','wizard',15,0,false,'passing').die;
  assert.equal(avoid(1,'rogue','wizard',15,15-face,false,'passing').hit,false);
  assert.equal(avoid(1,'rogue','wizard',15,14-face,false,'passing').hit,true);
  const ko=avoid(1,'rogue','wizard',30,6,true,'landing');
  assert.equal(ko.die,null);assert.equal(ko.hit,true);
  assert.deepEqual(split(7,true),{own:3,other:3});
  assert.deepEqual(split(7,false),{own:7,other:0});
  assert.throws(()=>avoid(1,'rogue','rogue',5,3,false,'passing'));
});
function episode(mode,extra=false){
  const rng={x:0,die(d){return ++this.x%d+1}};
  begin(614,mode);register({r:rng,rd:[]},[]);
  const roll=(room,turn,what)=>labelled(rng,room,turn,'guard',what,'cleric').die(20);
  roll('road',0,'initiative');
  if(extra)roll('road',1,'other');
  roll('h6',0,'initiative');
  const value=roll('h6',1,'blade');
  return {value,rows:receipt()};
}
test('an extra action cannot silently change a later guard roll',()=>{
  assert.notEqual(episode('observe').value,episode('observe',true).value);
  for(const mode of ['event','fixedInit']){
    const a=episode(mode),b=episode(mode,true);
    assert.equal(a.value,b.value);
    assert.equal(a.rows.at(-2)[5],b.rows.at(-2)[5]);
    assert.notEqual(a.rows.at(-1)[4],b.rows.at(-1)[4]);
  }
  assert.equal(episode('fixedInit').rows[0][5],episode('observe').rows[0][5]);
});

import {plan,reach,validatePosition} from '../strength/adventure/well_floor.mjs';
test('an unconscious ally can be passed but not used as the voluntary endpoint',()=>{
 for(const mode of ['square','alternating']){
  const actors=[{id:'ally',xy:[0,5,0],rough:true},{id:'a',xy:[-5,5,0],block:true}];
  const trip=plan('road',mode,[15,5,0],[-5,5,0],actors,30,5,false,1,1,'goblin');
  assert.notDeepEqual(trip.point,[0,5,0]);
  assert.equal(reach(mode,trip.point,[-5,5,0]),5);
  validatePosition('road',trip.point,actors);
  assert.throws(()=>validatePosition('road',[0,5,0],actors));
 }
});
test('a retreat pays the complete stair path including both changes in height',()=>{
 for(const mode of ['square','alternating']){
  const captive={id:'guide',xy:[30,0,10],hostage:true};
  const a=plan('h6',mode,[20,0,0],[30,-5,10],[captive],40,0,true,77,4,'boss');
  assert.deepEqual(a.point,[30,-5,10]);
  assert.deepEqual(a.path,[[20,0,0],[25,0,5],[30,-5,10]]);
  assert.equal(a.feet,mode==='square'?20:25);
 }
});
test('same budgets and threats allow the same positions regardless of unit order',()=>{
 const actors=[{id:'enemy',xy:[0,0,0],block:true},{id:'ally',xy:[5,0,0]}];
 const path=units=>plan('road','square',[10,0,0],[0,0,0],units,5,5,false,4,3,'guard');
 const first=path(actors);
 assert.deepEqual(first,path(actors.slice().reverse()));
 assert.ok(first.feet<=5&&first.point[1]!==0);
});
