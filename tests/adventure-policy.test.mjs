import test from 'node:test';
import assert from 'node:assert/strict';
import {compileForecast,chooseAction} from '../strength/adventure/policy.mjs';
const op=(id,require,effect,more={})=>({id,sourceRef:'synthetic:reviewed-model',actor:'a',channel:'main',duration:1,require:{facts:require},outcomes:[{probability:1,effect}],...more});
const decide=(state,operators,capacities={},extra={})=>chooseAction({state,model:compileForecast({operators,capacities,goal:{kind:'all',facts:{done:true}}}),deadline:30,nodeBudget:5000,horizon:24,...extra});

test('a source-backed seven-step information/preparation/delivery path is discovered',()=>{
  const stages=['found','reported','rested','prepared','cast','carried','done'];
  const actions=stages.map((s,i)=>op(String(i),{[s]:false,...(i?{[stages[i-1]]:true}:{})},{facts:{[s]:true},...(s==='rested'?{set:{slot:1,changes:1}}:{})},
    s==='prepared'?{cost:{changes:1}}:s==='cast'?{cost:{slot:1}}:{}));
  const state={time:0,facts:Object.fromEntries(stages.map(s=>[s,false])),resources:{slot:0,changes:0}};
  const r=decide(state,actions,{slot:1,changes:1});
  assert.equal(r.actionId,'0');assert.equal(r.predictedValue,1);
  assert.equal(r.kind,'forecast-only');assert.ok(r.diagnostics.complete);
  assert.deepEqual(state.resources,{slot:0,changes:0});
});

test('uncertain information is valued by all branches, then observed facts change the next action',()=>{
  const actions=[op('observe',{unknown:true},{},{outcomes:[
    {probability:.5,effect:{facts:{unknown:false,a:true}}},{probability:.5,effect:{facts:{unknown:false,b:true}}}]}),
    op('open-a',{a:true,done:false},{facts:{done:true}},{cost:{key:1}}),
    op('open-b',{b:true,done:false},{facts:{done:true}},{cost:{key:1}}),
    op('guess',{unknown:true},{},{outcomes:[{probability:.4,effect:{facts:{unknown:false,done:true}}},{probability:.6,effect:{facts:{unknown:false}}}]})];
  const state={time:0,facts:{unknown:true,a:false,b:false,done:false},resources:{key:1}};
  const r=decide(state,actions,{key:1});assert.equal(r.actionId,'observe');assert.equal(r.predictedValue,1);
  assert.equal(decide({...state,facts:{unknown:false,a:true,b:false,done:false}},actions,{key:1}).actionId,'open-a');
  assert.deepEqual(r,decide(structuredClone(state),actions,{key:1}));
  assert.throws(()=>decide({...state,hiddenWorld:{answer:'a'}},actions,{key:1}),/non-observable/);
});

test('two actors can overlap guard and work, while one channel cannot overlap itself',()=>{
  const actions=[op('guard',{done:false,guarding:false},{facts:{guarding:false}},{duration:3,start:{facts:{guarding:true}}}),
    op('work',{guarding:true,done:false},{facts:{done:true}},{actor:'b',duration:2,throughout:{facts:{guarding:true}}})];
  const state={time:0,facts:{done:false,guarding:false},resources:{}};
  const r=decide(state,actions,{}, {deadline:3});assert.equal(r.actionId,'guard');assert.equal(r.predictedValue,1);
  const blocked=actions.map(a=>({...a,actor:'a'}));assert.equal(decide(state,blocked,{}, {deadline:3}).predictedValue,0);
});

test('unprepared and unaffordable operations are not eligible first actions',()=>{
  const cast=op('cast',{prepared:true,done:false},{facts:{done:true}},{cost:{slot:1}});
  for(const state of [{time:0,facts:{prepared:false,done:false},resources:{slot:1}}, {time:0,facts:{prepared:true,done:false},resources:{slot:0}}])
    assert.equal(decide(state,[cast],{slot:1}).actionId,null);
});

test('a newly registered route can solve the same goal without editing a task list',()=>{
  const state={time:0,facts:{done:false,prepared:false},resources:{slot:0,key:1}};
  const cast=op('spell',{prepared:true,done:false},{facts:{done:true}},{cost:{slot:1}});
  assert.equal(decide(state,[cast],{slot:1,key:1}).predictedValue,0);
  const r=decide(state,[cast,op('key',{done:false},{facts:{done:true}},{cost:{key:1}})],{slot:1,key:1});
  assert.equal(r.actionId,'key');assert.equal(r.predictedValue,1);
});

test('invalid models and truncated search cannot claim complete measurements',()=>{
  const a=op('step',{done:false},{facts:{step:true}}), state={time:0,facts:{done:false},resources:{}};
  for(const bad of [{...a,sourceRef:''},{...a,duration:-1},{...a,outcomes:[]},
    {...a,outcomes:[{probability:NaN,effect:{}}]},{...a,outcomes:[{probability:.2,effect:{}}]}])
    assert.throws(()=>decide(state,[bad]));
  const r=decide(state,[a],{}, {nodeBudget:1,horizon:1});assert.equal(r.diagnostics.complete,false);
  assert.ok(r.diagnostics.horizonCutoff||r.diagnostics.budgetCutoff);
  assert.ok(!Object.hasOwn(r,'successRate'));
});


test('the exclusive deadline cancels completion without erasing earlier protected work',()=>{
  const state={time:0,facts:{done:false},resources:{slot:1}};
  const cast=op('cast',{done:false},{facts:{done:true}},{duration:3,cost:{slot:1},payment:'completion'});
  assert.equal(decide(state,[cast],{slot:1},{deadline:3}).predictedValue,0);
  assert.equal(decide(state,[cast],{slot:1},{deadline:4}).predictedValue,1);
  const instant=op('instant',{done:false},{facts:{done:true}},{duration:0});
  assert.equal(decide({...state,time:3},[instant],{slot:1},{deadline:3}).actionId,null);
});

test('compiled public forecasts cannot be changed through nested references',()=>{
  const source=op('step',{done:false},{facts:{done:true}});
  const model=compileForecast({capacities:{},operators:[source],goal:{kind:'all',facts:{done:true}}});
  source.outcomes[0].effect.facts.done=false;
  assert.equal(model.operators[0].outcomes[0].effect.facts.done,true);
  assert.throws(()=>{model.operators[0].outcomes[0].probability=0;},TypeError);
  assert.throws(()=>model.operators.push(source),TypeError);
});


test('work can finish under protection whose planned duration extends beyond the mission deadline',()=>{
  const state={time:0,facts:{done:false,guarding:false},resources:{}};
  const guard=op('guard',{done:false,guarding:false},{facts:{guarding:false}},
    {duration:30,start:{facts:{guarding:true}},failure:{facts:{guarding:false}}});
  const work=op('work',{done:false,guarding:true},{facts:{done:true}},
    {actor:'b',duration:2,throughout:{facts:{guarding:true}}});
  const r=decide(state,[guard,work],{}, {deadline:5});
  assert.equal(r.actionId,'guard');assert.equal(r.predictedValue,1);
  const pending={...state,facts:{done:false,guarding:true},pending:[{operatorId:'guard',due:30}]};
  assert.equal(decide(pending,[guard,work],{}, {deadline:5}).predictedValue,1);
});

test('a pointless unfinished cast need not be started merely because it is declarable',()=>{
  const state={time:0,facts:{done:false},resources:{slot:1}};
  const cast=op('cast',{done:false},{facts:{done:true}},{duration:30,cost:{slot:1}});
  const r=decide(state,[cast],{slot:1},{deadline:5});
  assert.equal(r.actionId,null);assert.equal(r.wait,false);assert.equal(r.predictedValue,0);
  assert.deepEqual(state.resources,{slot:1});
});
