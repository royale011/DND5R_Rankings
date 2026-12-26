import {test} from 'node:test';
import assert from 'node:assert/strict';
import {passage,pausePlan,observe,dropBudget} from '../strength/adventure/shaft_rules.mjs';
import {arrange} from '../strength/adventure/shaft_order.mjs';

const choice={intent:'hold',brace:'shelf',people:4,signals:1,elapsed:30,lightLeft:3550};
test('a choice uses elapsed time and signals, not the time until a future rescue',()=>{
  assert.equal(pausePlan({...choice,enemyHP:0,hazard:false}), 'wait');
  assert.equal(pausePlan({...choice,enemyHP:90,roll:1,hazard:true}), 'wait');
  assert.equal(pausePlan({...choice,brace:'none'}), 'no-stop');
  assert.equal(pausePlan({...choice,signals:4}), 'together');
  assert.equal(pausePlan({...choice,lightLeft:300}), 'light');
  assert.equal(pausePlan({...choice,intent:'tandem',signals:2}), 'pair');
  assert.equal(pausePlan({...choice,intent:'press'}),'advance');
});
test('one minute is the grip policy only',()=>{
  assert.equal(pausePlan({...choice,brace:'grip',elapsed:59}),'wait');
  assert.equal(pausePlan({...choice,brace:'grip',elapsed:60}),'time');
  assert.equal(pausePlan({...choice,elapsed:660}),'wait');
  assert.throws(()=>pausePlan({...choice,signals:5}));
});
test('the remaining vertical distance must be paid separately',()=>{
  assert.deepEqual([0,1,2,3].map(i=>dropBudget(i,5*(i+1),30).reserve),[10,20,30,40]);
  assert.equal(dropBudget(2,15,30).elapsed,6);
  assert.throws(()=>dropBudget(5,0,30));
});
test('unaided passive hearing may overcome the waterfall but is not a warning of an attack',()=>{
  const r=observe({seed:2,listen:'passive',noise:[{kind:'fall',when:4}],glow:null,contact:9});
  assert.deepEqual(r.aware,['Ripper']);assert.equal(r.shared,false);assert.equal(r.warned,false);
  assert.equal(r.traces[0].value,18);assert.deepEqual(r.traces[0].faces,[]);
  const x=observe({seed:2,listen:'passive',noise:[{kind:'fall',when:4}],glow:null,contact:10});
  assert.equal(x.shared,true);assert.deepEqual(x.aware,['Klarg','Ripper','guard-a','guard-b']);
});
test('sound, advance light, the opening itself and a genuine warning are distinct',()=>{
  const inputs={seed:2,listen:'masked',noise:[{kind:'fall',when:0}],glow:null,contact:45};
  assert.deepEqual(observe(inputs).aware,[]);
  assert.deepEqual(observe({...inputs,glow:45}).aware,[]);
  assert.equal(observe({...inputs,glow:44}).aware.length,4);
  assert.equal(observe({...inputs,glow:44}).warned,false);
  assert.equal(observe({...inputs,external:true}).warned,true);
  assert.throws(()=>observe({...inputs,contact:-1}));
});
test('a slow passage is one incident, all eligible checks are separately addressed',()=>{
  const inputs={seed:88,listen:'active',noise:[{kind:'soft',when:0},{kind:'scrape',when:60}],glow:null,contact:600};
  const a=observe(inputs);
  assert.equal(a.traces.length,1);assert.equal(a.traces[0].faces.length,2);
  const b=observe({...inputs,listen:'pack',contact:2400});
  assert.equal(b.traces.length,4);assert.deepEqual(a.traces[0],b.traces[0]);
  assert.equal(observe({...inputs,listen:'ordinary'}).traces.length,2);
});
test('fall results are addressed by person and attempt across policies',()=>{
  const first=passage(113074038,'warlock',1,-1);
  assert.equal(first.damage,1);
  assert.equal(passage(113074038,'warlock',2,-1).damage,3);
  assert.equal(passage(113074038,'warlock',3,-1).result,'advance');
  assert.deepEqual(first,passage(113074038,'warlock',1,-1));
});
test('moving one seat preserves leader and relative order, except when they hold the only torch',()=>{
  const c=[{id:'cleric',stealth:1},{id:'rogue',canDash:true,stealth:7},{id:'warlock',stealth:3},{id:'wizard',canStrike:true,stealth:3}];
  assert.deepEqual(arrange('second',c,4,null),['cleric','wizard','rogue','warlock']);
  assert.deepEqual(arrange('last',c,4,null),c.map(v=>v.id));
  assert.deepEqual(arrange('leader',c,4,null),['rogue','cleric','warlock','wizard']);
  assert.deepEqual(arrange('signal',c,4,null),['cleric','wizard','warlock','rogue']);
  assert.deepEqual(arrange('last',c,4,'wizard'),['wizard','cleric','rogue','warlock']);
  assert.equal(arrange('signal',c.slice(0,3),4,null).length,3);
});

import {pickExit} from '../strength/adventure/lip_draw.mjs';
test('an unseen guard cannot decide which open cell looks safest',()=>{
  const near=(a,b)=>Math.max(...a.map((v,i)=>Math.abs(b[i]-v)))<=1;
  const p=(x,y)=>({path:[[0,0],[x,y]],used:5});
  const a=p(1,0),b=p(0,1);
  const decide=(options,mode,foes)=>pickExit(options,mode,111734001,'wizard',2,foes,near).selection;
  const blind=decide([a,b],'blind',[]);
  assert.equal(blind.choice,decide([b,a,a],'blind',[[2,0]]).choice);
  assert.equal(blind.eligible.length,2);
  assert.equal(decide([a,b],'aware',[[2,0]]).choice,'0,1');
  assert.equal(decide([a,b],'aware',[[0,2]]).choice,'1,0');
  assert.equal(pickExit([],'aware',1,'cleric',1,[],near),null);
});
