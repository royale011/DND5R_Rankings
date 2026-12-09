// Geometry witnesses only: none of these fixtures grants a spell or a slot.
import assert from 'node:assert/strict';
import test from 'node:test';
import {laneMap,stage,laneRound,fileTurns} from '../strength/adventure/gate_geometry.mjs';

const m=laneMap({lanes:1,diameter:10,originDepth:20,havenDepth:20});
function tick(positions,options={}){return laneRound({map:m,speed:30,dash:false,direction:1,capacity:20,positions,portalOpen:true,...options});}
const cells=rows=>rows.map(p=>p.x);

test('bounded floor and actual inscribed upright aperture, not diameter/5 lanes',()=>{
  assert.throws(()=>laneMap({lanes:2,diameter:10}),/rectangle/); // 10 ft wide but corners would clip
  assert.throws(()=>laneMap({lanes:4,diameter:20}),/rectangle/);
  assert.throws(()=>laneMap({diameter:21}),/spell limits/);
  assert.throws(()=>stage(m,21),/does not fit/);
  const tight=laneMap({...m,spacing:3,setback:2});assert.deepEqual(cells(stage(tight,4)),[-3,-6,-9,-12]);
});

test('a step to the front is not an entry; an entry is not intake; Dash uses this turn’s one action',()=>{
  const p=stage(m,7),a=tick(p);
  assert.deepEqual(cells(p),[-1,-2,-3,-4,-5,-6,-7]);
  assert.deepEqual(cells(a.positions),[5,4,3,2,1,0,-1]);
  assert.equal(a.entries.length,6);assert.equal(a.intakes.length,5);
  assert.ok(a.turns.every(t=>t.moved===30&&t.budget===30&&t.actionLeft===1));
  const b=tick(a.positions,{dash:true});assert.equal(b.entries.length,1);
  assert.ok(b.turns.every(t=>t.action==='Dash'&&t.actionLeft===0&&t.moved===60));
  const last=tick(b.positions);assert.ok(last.turns.every(t=>t.budget===30&&t.actionLeft===1),'no banked Dash');
});

test('no skip over occupied landings, no coalesced queue on refusal or at end of platform',()=>{
  let p=stage(m,8);
  for(let i=0;i<12;i++){
    const r=tick(p,{capacity:1});p=r.positions;
    assert.equal(new Set(cells(p)).size,8);
    assert.deepEqual(cells(p).slice(1),[0,-1,-2,-3,-4,-5,-6]);
    assert.ok(r.turns.every(t=>t.budget===30&&Math.abs(t.to-t.from)*5===t.moved));
    assert.deepEqual(r.intakes.at(-1),{id:p[1].id,accepted:false});
    if(i)assert.equal(r.entries.length,0);
  }
  assert.equal(p[0].x,19);
  assert.throws(()=>tick([p[1],{...p[1],id:'other'}]),/occupied/);
  const deck=laneMap({...m,havenDepth:2});p=stage(deck,4);
  for(let i=0;i<4;i++)p=tick(p,{map:deck}).positions;
  assert.deepEqual(cells(p),[1,0,-1,-2]);
});

test('one turn back through the other front and out of safety; distinct cells across repeated windows',()=>{
  let p=stage(m,3);
  for(let i=0;i<6;i++){
    const outward=tick(p);assert.equal(outward.intakes.length,3);assert.ok(outward.entries.every(e=>e.direction===1));
    const back=tick(outward.positions,{direction:-1});assert.ok(back.entries.every(e=>e.direction===-1));
    assert.deepEqual(back.entries.map(e=>e.id),[p[2].id,p[1].id,p[0].id]);
    assert.deepEqual(cells(back.positions),[-1,-2,-3]);p=back.positions;
  }
});

test('closed seam affects neither approach nor intake; reopening between turns does not buy another turn',()=>{
  const through=fileTurns(7,32),p=stage(laneMap({...m,setback:2}),8);
  let positions=p,portalOpen=false;
  function drive(to,direction=1){const batches=[];for(const {round,at} of through(to)){
    const b=tick(positions,{direction,portalOpen});positions=b.positions;batches.push({...b,round,at});}return batches;}
  assert.deepEqual(drive(7)[0].entries,[]);assert.deepEqual(cells(positions),[-1,-2,-3,-4,-5,-6,-7,-8]);
  portalOpen=true;assert.deepEqual(drive(12),[]);assert.equal(drive(13)[0].entries.length,6);
  portalOpen=false;const [closed]=drive(19);assert.deepEqual(closed.entries,[]);assert.deepEqual(closed.intakes,[{id:'evacuee-6',accepted:true}]);
  const [back]=drive(25,-1);assert.equal(back.entries.length,0);assert.equal(positions[5].x,0); // may leave hall, cannot return across seam
  portalOpen=true;assert.deepEqual(drive(25,-1),[]);const [reopen]=drive(31,-1);
  assert.equal(reopen.round,4);assert.ok(reopen.entries.some(e=>e.id==='evacuee-6'&&e.direction===-1));
  assert.ok(reopen.turns.every(t=>t.moved<=30));assert.deepEqual(drive(32),[]);
});
