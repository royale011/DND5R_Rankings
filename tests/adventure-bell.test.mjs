import test from 'node:test';
import assert from 'node:assert/strict';
import {approach,consider,handling} from '../strength/adventure/bell_policy.mjs';
import {selection} from '../strength/adventure/fungi_aim.mjs';
import {during,peer} from '../strength/adventure/field_picker.mjs';

const holder={id:'receiver',at:0,feet:5,chime:true,rod:false};
const striker={id:'threat',at:10,feet:10,rod:true,chime:false};
const decide=changes=>consider({strategy:'switch',knowsBell:true,knowsRod:true,observed:new Set(),
  choices:[holder,striker],blade:'dagger',travel:30,spent:false,melee:false,...changes});

test('a visible helper and a known alternative threat can redirect the next action',()=>{
  assert.equal(decide({}).shift,true);
  assert.equal(decide({knowsBell:false}).shift,false);
  assert.equal(decide({knowsRod:false}).shift,false);
  assert.equal(decide({knowsRod:false,observed:new Set(['threat'])}).shift,true);
  assert.equal(decide({choices:[holder]}).shift,false);
  assert.equal(decide({choices:[holder,{...striker,at:40,feet:40}]}).shift,false);
  assert.equal(decide({melee:true}).shift,false);
});

test('an empty hand permits collection, not guaranteed retention',()=>{
  assert.equal(decide({blade:'empty'}).canTake,true);
  assert.equal(decide({blade:'empty'}).shift,false);
  assert.equal(decide({blade:'empty',strategy:'relay'}).shift,true);
  assert.equal(decide({strategy:'secure'}).canTake,true);
  assert.equal(decide({strategy:'secure',spent:true}).canTake,false);
  assert.equal(decide({strategy:'take'}).shift,false);
  assert.equal(decide({blade:'empty',choices:[{...holder,feet:30},{...striker,feet:5}]}).canTake,false);
});

test('physical reach never refreshes the movement or hand budget',()=>{
  assert.deepEqual(approach(30,25,false),{feet:25,reachable:true});
  assert.equal(approach(30,24,false).reachable,false);
  assert.equal(approach(10,30,true).reachable,false);
  assert.equal(approach(5,0,true).reachable,true);
  const use=changes=>handling({strategy:'take',hand:'dagger',spent:false,before:false,reachable:true,...changes});
  assert.equal(use({}),'stow');
  assert.equal(use({before:true}),'utilize');
  assert.equal(use({hand:'empty'}),'pick');
  assert.equal(use({strategy:'release'}),'release-pick');
  assert.equal(use({strategy:'guard'}),'cover');
  assert.equal(use({spent:true}),'cover');
  assert.equal(use({reachable:false}),'leave');
});

test('a B6 tie is insensitive to coordinate noise and candidate order',()=>{
  const p=[{id:'one',xy:[5,0]},{id:'two',xy:[0,5+1e-11]},{id:'three',xy:[0,6]}];
  const run=xs=>selection(15,'drake',2,'approach',[0,0],xs,xs[0].id,'draw',
    e=>assert.deepEqual(e.candidates,['one','two']));
  assert.equal(run(p).id,run([p[1],p[0],p[2]]).id);
  const a=selection(15,'drake',2,'cone',[0,0],p.map((x,i)=>({...x,count:i+1})),'one','compare',e=>assert.equal(e.die,null));
  assert.equal(a.id,'three');
});

test('repeated observation and commitment use the same tie, not a second draw',()=>{
  const x=during(7,'1A',()=>{
    const first=peer('goblin',2,'strike',['p','q']);
    assert.equal(first,peer('goblin',2,'strike',['q','p']));
    assert.equal(peer('goblin',3,'strike',['p','q'],x=>x,x=>Number(x==='p')),'q');
    return first;
  });
  assert.equal(x.rolls.length,1);
  assert.equal(x.result,x.rolls[0].target);
  assert.throws(()=>during(7,'1A',()=>{throw Error('abort')}));
  assert.equal(during(7,'1A',()=>1).result,1);
});
