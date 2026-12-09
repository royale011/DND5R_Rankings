import assert from 'node:assert/strict';
import test from 'node:test';
import {eject, exampleScene, resolveObstacle, validDesign} from '../strength/adventure/obstacles.mjs';
import {compatible,proposals} from '../strength/adventure/obstacle_policy.mjs';

// Semantic fixtures only: these decisions do not attest to acquisition or payment.
const decide=(effect,b,design,more={})=>resolveObstacle({effect,b,site:{feet:1,seen:true,touch:true},design,now:10,actionId:'a3',duration:3600,...more});
const tunnel=(width=5,height=8,depth=20)=>({kind:'passage',width,height,depth});
const locks=(...kinds)=>kinds.map((kind,i)=>({kind,id:'lock-'+i,engaged:true}));

test('one mundane lock unlocks; independently unbar, unstick and suppress Arcane Lock on that object',()=>{
  const [b,other]=exampleScene().barriers;
  b.locks=locks('mundane','mundane','barred','arcane','other','stuck');
  const d=decide('release',b);assert.ok(d.ok);assert.deepEqual(Object.keys(d.patch),['locks']);
  assert.deepEqual(d.patch.locks.map(l=>l.engaged),[false,true,false,true,true,false]);
  assert.equal(d.patch.locks[3].until,610);assert.deepEqual(d.patch.locks[4],b.locks[4]);
  assert.deepEqual(other.locks,[]);assert.equal(b.open,false);
  const second=decide('release',{...b,...d.patch},undefined,{now:11});
  assert.equal(second.patch.locks[1].engaged,false);assert.equal(second.patch.locks[3].until,610);
  assert.equal(second.patch.locks[4].engaged,true);
});

test('Knock target/visibility/range, foreign magic and unresolved stacking',()=>{
  const [b,section]=exampleScene().barriers;b.locks=locks('barred');
  assert.equal(decide('release',section).ok,false);
  assert.equal(decide('release',b,undefined,{site:{feet:60,seen:true}}).ok,true);
  for(const site of [{feet:60.1,seen:true},{feet:1,seen:false}])assert.equal(decide('release',b,undefined,{site}).ok,false);
  b.locks=locks('other');assert.equal(decide('release',b).ok,false);
  b.locks=locks('arcane','arcane','mundane');assert.match(decide('release',b).gap,/multiple independent active Arcane Lock/);
  assert.deepEqual(b.locks,locks('arcane','arcane','mundane'));
});

test('chosen bore has actual dimensions, finite length, a cast surface and expiry',()=>{
  const [,b]=exampleScene().barriers;b.width=4;b.depth=22;
  for(const material of ['wood','stone','plaster','iron']){
    b.material=material;const d=decide('bore',b,tunnel());assert.equal(d.ok,material!=='iron');
    if(d.ok)assert.deepEqual(d.patch.opening,{width:4,height:8,depth:20,through:false,expires:3610,origin:b.front,actionId:'a3'});
  }
  b.material='wood';b.depth=16;
  assert.equal(decide('bore',b,tunnel(),{site:{seen:true,feet:30}}).patch.opening.through,true);
  assert.equal(decide('bore',b,tunnel(),{site:{seen:true,feet:31}}).ok,false);
  assert.equal(decide('bore',b,tunnel(),{site:{seen:false,feet:0}}).ok,false);
  for(const d of [tunnel(6),tunnel(5,9),tunnel(5,8,21),tunnel(0),tunnel(NaN)])assert.equal(validDesign('bore',d),false);
  const blocked=structuredClone(b);blocked.restrictions=[{spells:['bore'],from:0,until:11,sourceRef:'authored:protected-patch'}];
  assert.equal(decide('bore',blocked,tunnel()).ok,false);
  assert.equal(decide('bore',blocked,tunnel(),{now:11}).ok,true);
});

test('stone section and whole object are distinct; XPHB permits hinges and latch, not fine mechanisms',()=>{
  const [,b]=exampleScene().barriers;b.depth=6;b.width=20;
  const d=tunnel(4,5,5),coffer={kind:'coffer',hinges:2,latch:true};
  assert.equal(decide('reshape',b,d,{site:{seen:false,touch:true}}).patch.opening.through,false);
  assert.equal(decide('reshape',b,d,{site:{seen:true,touch:false}}).ok,false);
  b.depth=5;assert.equal(decide('reshape',b,d).patch.opening.through,true);assert.equal(decide('reshape',b,d).patch.opening.expires,null);
  assert.equal(validDesign('reshape',tunnel(5,5,6)),false);
  assert.equal(validDesign('reshape',{...coffer,hinges:3}),false);
  assert.equal(validDesign('reshape',{...coffer,gear:true}),false);
  assert.equal(decide('reshape',b,coffer).ok,false);
  b.form='object';for(const size of ['Tiny','Small','Medium','Large']){b.size=size;
    const d=decide('reshape',b,coffer);assert.equal(d.ok,size!=='Large');if(d.ok)assert.deepEqual(d.patch.shape,coffer);}
  b.material='wood';assert.equal(decide('reshape',b,tunnel(4,5,5)).ok,false);
});

test('ejection uses actual roots including loose objects and nested custody; nearest unoccupied per root',()=>{
  const [,b]=exampleScene().barriers;b.landings.reverse();
  const pos=(id,at,holder=null)=>({id,at,holder});
  const moved=eject(b,[pos('traveler',b.interior),pos('bag',b.interior,'traveler'),pos('key',b.interior,'bag'),pos('rock',b.interior),pos('guard','landing-A')]);
  assert.deepEqual(moved.map(e=>[e.ids,e.to,e.loads.map(p=>p.id)]),[[['traveler'],'landing-B',['traveler','bag','key']],[['rock'],'landing-C',['rock']]]);
});

test('pure discovery joins semantic compatibility with actual projected paths, not a mission string',()=>{
  const b={id:'J7',form:'section',seen:true,feet:22,touch:false};
  for(const material of [undefined,'wood','iron'])assert.equal(compatible('bore',{...b,material}),material!=='iron');
  assert.equal(compatible('release',b),false);assert.equal(compatible('reshape',b),false);
  const path={grantId:'g',spell:'Passwall',rank:5,route:'slot',effect:'bore'};
  const o={visible:{barriers:[b]},own:{state:{paths:[path]}}};const ds=proposals(o,'Passwall');
  assert.deepEqual(ds.map(d=>d.target),['J7']);assert.deepEqual(proposals({...o,briefing:'unrelated'},'Passwall'),ds);
  assert.deepEqual(proposals({...o,own:{state:{paths:[]}}},'Passwall'),[]);
});
