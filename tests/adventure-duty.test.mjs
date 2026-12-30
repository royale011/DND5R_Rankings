import assert from 'node:assert/strict';
import test from 'node:test';
import {basis,canGo,changes,accept,dutyOrder} from '../strength/adventure/duty_rules.mjs';

const H=3600,observer='sentry';
const order=(when,kind='missing')=>dutyOrder(when,kind,'wolf-check',observer,'kennel','lookout',30,20);
const check=(now,input={})=>basis({observer,now,assignment:order(600),...input});
const receipt={id:'wolf-check',from:'lookout',to:observer,post:'kennel',at:630};

test('An able guard needs a reason at this time and a free handoff',()=>{
  const free={actor:observer,alive:true,free:true,route:true,here:'pool',from:'pool',now:630};
  assert.equal(canGo(check(630,{assignment:null}),free),false);
  assert.equal(canGo(check(630),free),true);
  for(const patch of [{actor:'other'},{route:false},{alive:false},{free:false},{here:'den'},{now:631}]){
    assert.equal(canGo(check(630),{...free,...patch}),false);
  }
});

test('The messenger has until the agreed deadline including grace',()=>{
  assert.equal(check(629),null);
  assert.equal(check(630).since,630);
  assert.equal(check(630,{receipts:[receipt]}),null);
  for(const patch of [{from:'stranger'},{to:'other'},{post:'door'},{id:'earlier'},{at:631},{at:4}]){
    assert.deepEqual(check(630,{receipts:[{...receipt,...patch}]}),check(630));
  }
  assert.equal(check(631,{receipts:[{...receipt,at:631}]}),null);
  assert.equal(check(630,{cancelledAt:620}),null);
  assert.deepEqual(check(630,{cancelledAt:650}),check(630));
});

test('An observer cannot act on the remote post or future rolls',()=>{
  const hidden={party:'outside',grade:100,guardDead:true,alertAt:670,check:20};
  assert.equal(check(300,hidden),null);assert.deepEqual(check(630,hidden),check(630));
  assert.equal(check(650,{observer:'other'}),null);
  assert.equal(check(880,{assignment:{...order(640),expected:null}}),null);
  assert.equal(check(880,{assignment:{...order(640),due:null}}),null);
});

test('An order or local signal has an audience, a place and a time',()=>{
  for(const kind of ['order','signal']){
    const assignment=order(null,kind);
    const signal={kind,to:observer,post:'kennel',at:240,actionable:true};
    assert.equal(check(239,{assignment,signals:[signal]}),null);
    assert.equal(check(240,{assignment,signals:[signal]}).since,240);
    for(const patch of [{to:'stranger'},{post:'road'},{actionable:false},{at:12}]){
      assert.equal(check(300,{assignment,signals:[{...signal,...patch}]}),null);
    }
  }
});

test('Source periods need a phase and do not depend on PCs resting',()=>{
  assert.deepEqual(changes(2*H,4*H,12*H),[2*H,6*H,10*H]);
  assert.deepEqual(changes(2*H,6*H,12*H),[2*H,8*H]);
  assert.deepEqual(changes(11*H,24*H,72*H),[11*H,35*H,59*H]);
  assert.throws(()=>changes(null,4*H,24*H));
  assert.throws(()=>changes(4*H,0,24*H));
  const assignment=order(600,'handover');
  assert.equal(check(599,{assignment}),null);
  assert.equal(check(600,{assignment}).kind,'handover');
});

test('Checking a staffed post is not an alarm, and warnings do not stack',()=>{
  const facts={visible:true,confirmed:true,reported:true,at:150,firstAt:null};
  for(const field of ['visible','confirmed','reported'])
    assert.equal(accept({...facts,[field]:false}).status,'unconfirmed');
  assert.deepEqual(accept(facts),{firstAt:150,status:'new-warning'});
  assert.deepEqual(accept({...facts,firstAt:80}),{firstAt:80,status:'already-warned'});
});
