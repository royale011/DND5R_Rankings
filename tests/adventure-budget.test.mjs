import assert from 'node:assert/strict';
import test from 'node:test';
import {chooseAction,compileForecast,budgetSeries} from '../strength/adventure/policy.mjs';

const state={time:0,facts:{stage:0,done:false},resources:{}};
const outcome=(stage,probability=1)=>({probability,effect:{facts:{stage,done:stage===4}}});
function op(id,stage,to,extra={}){
  return {id,actor:'one',sourceRef:'public:route',channel:'exclusive',duration:1,
    require:{facts:{stage}},outcomes:[outcome(to)],...extra};
}
const direct=op('propose',0,4,{outcomes:[outcome(4,.6),outcome(5,.4)]});
const chain=['inspect','relay','agree','deliver'].map((name,i)=>op(name,i,i+1));
function trial(operators,nodeBudget=16,extra={},config={}){
  const model=compileForecast({operators,capacities:{},goal:{kind:'all',facts:{done:true}},...config});
  return chooseAction({state,model,deadline:10,nodeBudget,...extra});
}

test('two names for a proposal never take budget away from an indirect route',()=>{
  for(const b of [16,32,64,4000]){
    const plain=trial([...chain,direct],b);
    const aliases=trial([{...direct,id:'alternate'},...chain,direct,{...chain[2],id:'terms'}].reverse(),b);
    for(const x of [plain,aliases]){
      assert.equal(x.actionId,'inspect');
      assert.equal(x.lowerBound,1);
      assert.equal(x.upperBound,1);
      assert.equal(x.evaluated.length,3);
      assert.equal(x.diagnostics.complete,true);
      let p=x.plan;
      for(const a of chain){
        assert.equal(p.kind,'start');
        assert.equal(p.actionId,a.id);
        assert.equal(p.then.kind,'wait');
        p=p.then.branches[0].plan;
      }
      assert.equal(p.kind,'stop');
    }
    assert.equal(plain.diagnostics.expanded,aliases.diagnostics.expanded);
  }
});

test('retain all contingencies including a fallback, never promote progress to a proof',()=>{
  const actions=[direct,op('ask',0,1,{outcomes:[outcome(1,.4),outcome(2,.6)]}),
                 op('walk',1,4),op('barter',2,3),op('collect',3,4)];
  let last=0,priorUpper=1;
  for(let b=2;b<=64;b++){
    const x=trial(actions,b,{}, {progress:{done:.3}});
    assert.ok(x.lowerBound>=last && x.upperBound<=priorUpper);
    assert.ok(x.lowerBound<=x.predictedValue && x.predictedValue<=x.upperBound);
    assert.ok(x.diagnostics.expanded<=b);
    assert.equal(x.upperBound,1);
    if(x.lowerBound===1){
      assert.equal(x.plan.actionId,'ask');
      const plans=x.plan.then.branches.map(q=>q.plan);
      assert.deepEqual(plans.map(p=>p.actionId).sort(),['barter','walk']);
      assert.equal(plans.find(p=>p.actionId==='barter').then.branches[0].plan.actionId,'collect');
      assert.ok(Object.isFrozen(x.plan.then.branches));
    }
    last=x.lowerBound;priorUpper=x.upperBound;
  }
  assert.equal(last,1);
  const failed=trial([op('scout',0,9,{start:{facts:{hint:true}}})],32,{}, {progress:{hint:.45}});
  assert.equal(failed.predictedValue,0);
  assert.equal(failed.upperBound,0);
  assert.equal(failed.actionId,null);
});

test('unexamined options keep an upper bound even with a proven alternative',()=>{
  const x=trial([...chain,direct],6);
  assert.equal(x.lowerBound,.6);assert.equal(x.upperBound,1);
  assert.equal(x.diagnostics.complete,false);
  const blocked=trial([direct],1,{horizon:1});
  assert.equal(blocked.evaluated[1].lowerBound,0);
  assert.equal(blocked.evaluated[1].upperBound,1);
  assert.equal(blocked.diagnostics.horizonCutoff,true);
});

test('do not merge costs, provenance or actors, including pending declarations',()=>{
  const a=op('alpha',0,4,{cost:{key:1}});
  const b={...a,id:'beta'};
  const options=[a,b,{...a,id:'other',actor:'two'},{...a,id:'later',payment:'completion'},
    {...a,id:'other-source',sourceRef:'public:b'},{...a,id:'free',cost:{}}];
  const config={capacities:{key:1}},at={...state,resources:{key:1}};
  assert.throws(()=>trial(options,4,{state:at},config),/budget/);
  assert.equal(trial(options,64,{state:at},config).evaluated.length,6);
  const x=trial([a,b],4,{state:{...at,pending:[{operatorId:'beta',due:2}]}},config);
  assert.equal(x.plan.kind,'wait');assert.equal(x.lowerBound,1);
  assert.equal(x.plan.branches[0].plan.kind,'stop');
  assert.equal(at.resources.key,1);
});

test('repeated zero-time state is unresolved, and partial goals retain a legal stop',()=>{
  const loop=op('stall',0,0,{duration:0});
  const r=trial([loop],4,{}, {progress:{done:.2}});
  assert.ok(r.diagnostics.cycleCuts);assert.equal(r.diagnostics.complete,false);
  assert.equal(r.lowerBound,0);assert.equal(r.upperBound,1);
  const partial=trial([op('continue',0,1)],1,{}, {goal:{kind:'fraction',facts:{stage:1,done:true}}});
  assert.equal(partial.lowerBound,.5);
  assert.equal(partial.upperBound,1);
  assert.equal(partial.plan.then.branches[0].plan.kind,'stop');
});

test('the whole lower-budget policy remains available after exploring alternatives',()=>{
  const model=compileForecast({operators:[direct,...chain],capacities:{},goal:{kind:'all',facts:{done:true}}});
  const input={state,model,deadline:10};
  const [low,mid,high]=budgetSeries(input,[6,12,24]);
  assert.equal(low.plan.actionId,'propose');
  assert.equal(low.plan.then.branches.length,2);
  assert.equal(low.plan.then.branches[0].plan.kind,'stop');
  assert.equal(mid.upperBound,1);assert.equal(high.lowerBound,1);
  assert.deepEqual(low.plan,high.evaluated.find(x=>x.actionId==='propose').plan);
  assert.throws(()=>budgetSeries(input,[16,16]),/increase/);
  assert.throws(()=>budgetSeries(input,[]),/missing/);
});

test('a temporary start effect does not count if the clock interrupts it',()=>{
  const temporary=op('start',0,4,{start:{facts:{done:true}},duration:10,failure:{facts:{done:false}}});
  const full=trial([temporary]);
  assert.equal(full.evaluated[1].lowerBound,0);
  assert.equal(full.evaluated[1].upperBound,0);
  assert.equal(full.evaluated[1].plan.then.kind,'wait');
  const partial=trial([temporary],2,{horizon:1});
  assert.equal(partial.lowerBound,0);assert.equal(partial.upperBound,1);
});

test('one visible result cannot reveal which latent branch was sampled',()=>{
  const a=op('ask',0,1,{outcomes:[outcome(1,.5),outcome(1,.5)]});
  const r=trial([a,...chain.slice(1)],7);
  assert.equal(r.plan.then.branches.length,1);
  assert.equal(r.plan.then.branches[0].probability,1);
  assert.equal(r.lowerBound,1);
});

test('expired protection ends before the next completion even between ticks',()=>{
  const guard=op('guard',0,0,{duration:5,throughout:{before:1},failure:{facts:{ready:false}}});
  const work=op('work',0,4,{actor:'other',duration:2,throughout:{facts:{ready:true}},
    require:{facts:{ready:true},before:1}});
  const s={...state,facts:{...state.facts,ready:true},pending:[{operatorId:'guard',due:5},{operatorId:'work',due:2}]};
  const r=trial([guard,work],32,{state:s});
  assert.equal(r.upperBound,0);
});

test('roundoff cannot expand the unknown upper bound or enter hidden details',()=>{
  const action=op('act',0,0,{require:{},outcomes:[outcome(1,.5),outcome(2,.50000000005)]});
  const model=compileForecast({operators:[action],capacities:{},goal:{kind:'all',facts:{done:true}}});
  for(const r of budgetSeries({state,model,deadline:4,horizon:5},[1,3,6,12]))
    assert.ok(r.upperBound<=1);
  assert.throws(()=>trial([{...action,world:'secret'}]),/field/);
  assert.throws(()=>trial([action],5,{state:{...state,pending:[{operatorId:'act',due:3,hidden:true}]}}),/field/);
});

test('tiny but positive failure branches cannot round into a proven success',()=>{
  const a=op('a',9,4,{outcomes:[outcome(4,.5),outcome(4,.5-2**-54),outcome(0,2**-54)]});
  const b=op('b',9,4,{actor:'other',outcomes:[{probability:1,effect:{}}]});
  const input={state:{...state,pending:[{operatorId:'a',due:1},{operatorId:'b',due:2}]},
    model:compileForecast({operators:[a,b],capacities:{},goal:{kind:'all',facts:{done:true}}}),deadline:3,horizon:3};
  const [early,late]=budgetSeries(input,[1,3]);
  assert.equal(early.hasPendingGap,true);assert.equal(late.hasPendingGap,false);
  assert.equal(early.allBranchesMeetGoal,false);assert.equal(late.allBranchesMeetGoal,false);
  assert.equal(late.diagnostics.complete,true);
  assert.equal(trial(chain).allBranchesMeetGoal,true);
});

test('cannot restore already broken protection after the fact',()=>{
  const a=op('a',9,4,{throughout:{facts:{ready:true}}});
  const b=op('b',9,4,{actor:'other',outcomes:[{probability:1,effect:{facts:{ready:true}}}]});
  const s={...state,facts:{...state.facts,ready:false},pending:[{operatorId:'a',due:2},{operatorId:'b',due:1}]};
  assert.throws(()=>trial([a,b],8,{state:s}),/expired pending/);
});
