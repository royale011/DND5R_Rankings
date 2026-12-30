import assert from 'node:assert/strict';
import test from 'node:test';
import {inFall, distance, connect, coverPlan, shuttle, trail, lip, mouth} from '../strength/adventure/return_map.mjs';

test('The western queue, slope and stream mouth are distinct',()=>{
  assert.equal(inFall([9,6,0],'single'),true);
  assert.equal(inFall([10,6],'single'),false);
  assert.equal(inFall([10,6],'slope'),true);
  assert.equal(inFall([11,6],'slope'),false);
  assert.equal(inFall([11,6],'mouth'),true);
  for(const p of [[8,6],[6,5],[11,7]])assert.equal(inFall(p,'mouth'),false);
  assert.throws(()=>inFall(lip,'unknown'));
});

test('Return from a paid position stops adjacent, never in the patient square',()=>{
  const help=connect([6,5],lip,'square',2);
  assert.deepEqual(help.path,[[6,5],[7,5],[8,6]]);
  assert.equal(help.paid,25);
  assert.equal(distance('square',trail(help.end,[6,5]),2),20);
  assert.equal(distance('alternating',[[6,5],[7,6],[8,5]]),15);
  assert.equal(distance('square',[[6,5],[7,6],[8,5]]),10);
  assert.throws(()=>distance('square',[mouth,lip]));
  assert.throws(()=>distance('other',[lip]));
});

const member=(id,point,up)=>({id,point,pace:30,rank:0,rise:0,up,hand:up,stable:!up});
test('Two separate carries require a free hand, time and both watchers',()=>{
  const a=member('A',[6,5],true),b=member('B',lip,false),c=member('C',[10,6],false);
  assert.equal(coverPlan([a,b,c],'square'),null);
  assert.equal(coverPlan([{...a,hand:false},b],'square'),null);
  assert.equal(shuttle([a,b,c],'square',['bearer1']),null);
  assert.equal(shuttle([a,b,{...c,stable:false}],'square',['bearer1','bearer2']),null);
  const s=shuttle([a,b,c],'square',['bearer1','bearer2']);
  assert.equal(s.legs.length,2);
  assert.equal(s.legs[0].back,24);
  assert.equal(s.legs[1].back,0);
  assert.deepEqual(s.pairs[1].from,mouth);
  assert.deepEqual(s.legs[0].people,['A','B','bearer1']);
  assert.deepEqual(s.legs[1].people,['A','C','bearer2']);
  assert.equal(s.travel,s.legs[0].seconds+24+s.legs[1].seconds);
  assert.ok(s.legs.every(t=>t.seconds===6*Math.ceil(t.feet*2/30)));
});
