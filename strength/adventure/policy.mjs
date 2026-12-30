// Forecast-only planning over data compiled from reviewed PUBLIC observations.
const cp=structuredClone, num=Number.isFinite, integer=x=>Number.isSafeInteger(x)&&x>=0;
const freeze=x=>{if(x&&typeof x==='object'){Object.freeze(x);for(const v of Object.values(x))freeze(v);}return x;};
function ok(x,m){if(!x)throw new Error(m);}
const canon=x=>Array.isArray(x)?x.map(canon):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canon(x[k])])):x;
export const observableKey=x=>JSON.stringify(canon(x));
function record(x){ok(x&&Object.getPrototypeOf(x)===Object.prototype,'expected data record');}
function facts(x){record(x);for(const v of Object.values(x))ok(typeof v==='boolean'||typeof v==='number'&&num(v),'facts must be boolean/numeric, not hidden answer strings');}
function amounts(x){record(x);for(const v of Object.values(x))ok(typeof v==='number'&&num(v)&&v>=0,'invalid resource amount');}
function requirement(r){record(r);ok(Object.keys(r).every(k=>['facts','minimum','before'].includes(k)),'unknown requirement');facts(r.facts??{});amounts(r.minimum??{});if(r.before!==undefined)ok(integer(r.before),'invalid deadline');}
function meets(s,r={}){return Object.entries(r.facts??{}).every(([k,v])=>s.facts[k]===v)&&Object.entries(r.minimum??{}).every(([k,v])=>(s.resources[k]??-Infinity)>=v)&&(r.before===undefined||s.time<r.before);}
function effect(e,caps){record(e);ok(Object.keys(e).every(k=>['facts','set','gain','recover'].includes(k)),'unknown effect');facts(e.facts??{});for(const kind of ['set','gain','recover']){amounts(e[kind]??{});for(const k of Object.keys(e[kind]??{}))ok(Object.hasOwn(caps,k),'unknown resource');}for(const [k,v] of Object.entries(e.set??{}))ok(v<=caps[k],'resource set exceeds capacity');}
function changed(s,e,m){const n=cp(s);Object.assign(n.facts,e.facts??{});Object.assign(n.resources,e.set??{});for(const [k,v] of Object.entries(e.gain??{}))n.resources[k]+=v;for(const [k,v] of Object.entries(e.recover??{}))n.resources[k]=Math.min(m.capacities[k],n.resources[k]+v);for(const [k,v] of Object.entries(n.resources))ok(num(v)&&v>=0&&v<=m.capacities[k],'forecast exceeds resource capacity');return n;}

/** Forecast operators contain only sourceRef/id/actor/channel/lane, duration,
 * require/throughout, start effects, costs, payment phase, and outcome DATA.
 * Source-qualified extra lanes must still be authorized by the real resolver.
 * Costs and predictions here never mutate an Actor or count as observations. */
export function compileForecast({capacities,operators,goal,progress={}}){
  amounts(capacities);facts(goal.facts??{});amounts(progress);
  ok(['all','any','fraction'].includes(goal.kind)&&Object.keys(goal.facts).length,'public mission goal required');
  const ids=new Set();
  const ops=operators.map(raw=>{
    record(raw);
    ok(Object.keys(raw).every(k=>['id','actor','channel','lane','sourceRef','duration','require','throughout',
      'cost','start','failure','payment','outcomes'].includes(k)),'unreviewed forecast field');
    ok(raw.lane===undefined||typeof raw.lane==='string'&&raw.lane,'invalid lane');
    ok(typeof raw.id==='string'&&raw.id&&!ids.has(raw.id),'duplicate/invalid operator');ids.add(raw.id);
    ok(typeof raw.sourceRef==='string'&&raw.sourceRef,'missing source');
    ok(typeof raw.actor==='string'&&raw.actor&&typeof raw.channel==='string'&&raw.channel,'actor/channel required');
    ok(integer(raw.duration),'invalid duration');
    const a=cp({require:{},throughout:{},cost:{},start:{},failure:{},payment:'start',...raw});
    ok(['start','completion'].includes(a.payment),'unknown payment phase');
    requirement(a.require);requirement(a.throughout);amounts(a.cost);for(const k of Object.keys(a.cost))ok(Object.hasOwn(capacities,k),'unknown paid resource');
    effect(a.start,capacities);effect(a.failure,capacities);
    ok(Array.isArray(a.outcomes)&&a.outcomes.length,'missing forecast is a coverage gap');
    let sum=0;for(const o of a.outcomes){
      record(o);ok(Object.keys(o).every(k=>['probability','effect'].includes(k)),'unknown outcome field');
      ok(typeof o.probability==='number'&&num(o.probability)&&o.probability>0&&o.probability<=1,'invalid probability');sum+=o.probability;effect(o.effect,capacities);}
    ok(Math.abs(sum-1)<1e-10,'probabilities must sum to one');
    // Accepted roundoff must not inflate a probability after several branches.
    for(const o of a.outcomes)o.probability/=sum;
    return a;
  }).sort((a,b)=>a.id.localeCompare(b.id));
  return freeze({capacities:cp(capacities),operators:ops,goal:cp(goal),progress:cp(progress)});
}
function goalValue(s,g){const v=Object.entries(g.facts).map(([k,x])=>s.facts[k]===x);return g.kind==='all'?Number(v.every(Boolean)):g.kind==='any'?Number(v.some(Boolean)):v.filter(Boolean).length/v.length;}
const affordable=(s,a)=>Object.entries(a.cost).every(([k,v])=>s.resources[k]>=v);
function pay(s,a){const n=cp(s);for(const [k,v] of Object.entries(a.cost))n.resources[k]-=v;return n;}
const conflict=(a,b)=>a.actor===b.actor&&(a.channel==='exclusive'||b.channel==='exclusive'||a.channel===b.channel&&(a.lane??a.channel)===(b.lane??b.channel));
function invalidated(s,m){let n=s;for(;;){const p=n.pending.find(p=>!meets(n,p.action.throughout));if(!p)return n;n=cp(n);n.pending=n.pending.filter(x=>x.serial!==p.serial);n=changed(n,p.action.failure,m);}}
function start(s,a,m){let n=changed(a.payment==='start'?pay(s,a):cp(s),a.start,m);n.pending.push({serial:n.serial++,due:s.time+a.duration,action:a});return invalidated(n,m);}
function next(s,m,deadline){const p=[...s.pending].sort((a,b)=>a.due-b.due||a.serial-b.serial)[0];if(!p)return[];let n=cp(s);
  // A time-limited condition can lapse before the next scheduled completion.
  // Resolve its failure at that instant so it cannot protect later work.
  const expires=s.pending.reduce((at,q)=>Math.min(at,q.action.throughout.before??Infinity),Infinity);
  if(expires<=p.due&&expires<deadline){
    n.time=Math.max(s.time,expires);
    return [{probability:1,state:invalidated(n,m)}];
  }
  // Like Session: the exclusive deadline cancels pending work before any
  // same-instant completion. Start effects may still protect earlier work.
  if(p.due>=deadline){n.time=deadline;const canceled=n.pending;n.pending=[];for(const q of canceled)n=changed(n,q.action.failure,m);return[{probability:1,state:n}];}
  n.time=p.due;n.pending=n.pending.filter(x=>x.serial!==p.serial);if(!meets(n,p.action.throughout)||p.action.payment==='completion'&&!affordable(n,p.action))return[{probability:1,state:invalidated(changed(n,p.action.failure,m),m)}];if(p.action.payment==='completion')n=pay(n,p.action);return p.action.outcomes.map(o=>({probability:o.probability,state:invalidated(changed(n,o.effect,m),m)}));}

/** state: {time,facts,resources,pending?:[{operatorId,due}]} from known state.
 * Pending operator identities are OWN/communicated actions, never hidden enemy
 * plans. Outcomes remain forecasts from model data, not the actual future.
 * Search is finite and contingent; returned values are NOT task measurements. */
export function chooseAction({state,model,deadline,nodeBudget=4000,horizon=24}){
  ok(Object.keys(state).every(k=>['time','facts','resources','pending'].includes(k)),'non-observable state field');
  ok(integer(state.time)&&integer(deadline)&&deadline>=state.time,'invalid clock');
  ok(integer(nodeBudget)&&nodeBudget>0&&integer(horizon)&&horizon>0,'positive budgets required');
  facts(state.facts);amounts(state.resources);
  ok(Object.keys(state.resources).length===Object.keys(model.capacities).length&&Object.entries(state.resources).every(([k,v])=>Object.hasOwn(model.capacities,k)&&v<=model.capacities[k]),'resources do not match capacities');
  // The ID is just a label in this model. Preserve every difference in source,
  // payment, timing, actor, lane and consequence. Keep aliases addressable.
  const groups=new Map(), keys=new Map();
  for(const a of model.operators){
    const {id,...body}=a, key=observableKey(body);
    keys.set(id,key);
    if(!groups.has(key)||id<groups.get(key).id)groups.set(key,a);
  }
  const ops=[...groups.keys()].sort().map(key=>groups.get(key));
  const pending=(state.pending??[]).map((p,serial)=>{
    record(p);
    ok(Object.keys(p).every(k=>['operatorId','due'].includes(k)),'unknown pending field');
    const action=groups.get(keys.get(p.operatorId));
    ok(action&&integer(p.due)&&p.due>=state.time,'invalid known pending action');
    return {serial,due:p.due,action};
  });
  const initial={time:state.time,facts:cp(state.facts),resources:cp(state.resources),pending,serial:pending.length};
  ok(pending.every(p=>meets(initial,p.action.throughout)),'expired pending work in initial observation');
  const stats={expanded:0,budgetCutoff:false,horizonCutoff:false,cycleCuts:0,aliases:keys.size-ops.length};
  const legal=(s,a)=>s.time<deadline&&s.time<(a.throughout.before??Infinity)&&integer(s.time+a.duration)&&meets(s,a.require)&&
    affordable(s,a)&&!s.pending.some(p=>conflict(a,p.action));
  function signature(s){
    // Future cancellation reads insertion order too. Preserve relative serial
    // order but ignore absolute sequence numbers and cosmetic IDs.
    return observableKey({time:s.time,facts:s.facts,resources:s.resources,
      pending:s.pending.map(p=>[p.due,p.action.id])});
  }
  const stop=g=>({allBranchesMeetGoal:g===1,hasPendingGap:false,lowerBound:g,upperBound:g,predictedValue:g,complete:true,plan:{kind:'stop'}});
  function cutoff(s,g){
    // Stopping yields the current fraction only if nothing still has to settle.
    const progress=Object.entries(model.progress).reduce((v,[k,w])=>v+(s.facts[k]===true?w:0),0);
    const pending=s.pending.length>0;
    return {allBranchesMeetGoal:false,hasPendingGap:pending,lowerBound:pending?0:g,upperBound:1,complete:false,
      predictedValue:g+(1-g)*Math.min(.49,progress),plan:{kind:pending?'unresolved':'stop'}};
  }
  // Preserve stop or wait on exact ties, then use public semantic order.
  // A larger DFS prefix can always replay the lower-valued plan. A heuristic
  // may guide an unresolved tie, but can never replace proved delivery.
  function preferred(a,b){
    if(a.allBranchesMeetGoal!==b.allBranchesMeetGoal)return b.allBranchesMeetGoal?b:a;
    return b.lowerBound>a.lowerBound||
      (b.lowerBound===a.lowerBound&&b.predictedValue>a.predictedValue)?b:a;
  }
  function maximum(options){
    const best=options.reduce(preferred);
    return {...best,upperBound:options.reduce((v,o)=>Math.max(v,o.upperBound),0),
      complete:options.every(o=>o.complete)};
  }
  function follow(s,a,depth,budget,path){
    if(a){
      const child=search(start(s,a,model),depth,budget,path);
      return {...child,plan:{kind:'start',actionId:a.id,then:child.plan}};
    }
    // Two indistinguishable observations must share the same continuation.
    const outcomes=new Map();
    for(const o of next(s,model,deadline)){
      const key=signature(o.state), previous=outcomes.get(key);
      if(previous)previous.probability+=o.probability;
      else outcomes.set(key,o);
    }
    let allBranchesMeetGoal=true,hasPendingGap=false;
    let lowerBound=0,upperBound=0,predictedValue=0,complete=true;
    const branches=[];
    for(const [observation,{probability,state}] of outcomes){
      const r=search(state,depth,budget,path);
      lowerBound+=probability*r.lowerBound;
      upperBound+=probability*r.upperBound;
      predictedValue+=probability*r.predictedValue;
      complete&&=r.complete;
      allBranchesMeetGoal&&=r.allBranchesMeetGoal;
      hasPendingGap||=r.hasPendingGap;
      branches.push({observation,probability,plan:r.plan});
    }
    const mass=branches.reduce((n,b)=>n+b.probability,0);
    // Positive branches can round away in a floating-point sum. Never use
    // an averaged value of 1 as a logical guarantee, even after exhaustion.
    return {allBranchesMeetGoal,hasPendingGap,lowerBound:lowerBound/mass,upperBound:upperBound/mass,predictedValue:predictedValue/mass,
      complete,plan:{kind:'wait',branches}};
  }
  function search(s,depth,budget,path){
    const g=goalValue(s,model.goal);
    if(g===1&&!s.pending.length)return stop(g);
    if(!depth){stats.horizonCutoff=true;return cutoff(s,g);}
    if(!budget.n){stats.budgetCutoff=true;return cutoff(s,g);}
    const key=signature(s);
    if(path.has(key)){stats.cycleCuts++;return cutoff(s,g);}
    budget.n--;stats.expanded++;
    path.add(key);
    const options=[s.pending.length?follow(s,null,depth-1,budget,path):stop(g)];
    for(const a of ops)if(legal(s,a))options.push(follow(s,a,depth-1,budget,path));
    path.delete(key);
    return maximum(options);
  }
  const roots=[...(pending.length?[null]:[]),...ops.filter(a=>legal(initial,a))];
  ok(roots.length<=nodeBudget,'budget must inspect each first alternative');
  const allocation=Math.floor(nodeBudget/Math.max(1,roots.length));
  const evaluated=pending.length?[]:[{actionId:null,wait:false,expanded:0,...stop(goalValue(initial,model.goal))}];
  for(const a of roots){
    const budget={n:allocation};
    const result=follow(initial,a,horizon-1,budget,new Set([signature(initial)]));
    evaluated.push({actionId:a?.id??null,wait:!a,expanded:allocation-budget.n,...result});
  }
  const {actionId,wait,predictedValue,lowerBound,upperBound,complete,plan,
    allBranchesMeetGoal,hasPendingGap}=maximum(evaluated);
  return freeze({kind:'forecast-only',actionId,wait,predictedValue,lowerBound,upperBound,plan,evaluated,allBranchesMeetGoal,hasPendingGap,
    diagnostics:{...stats,nodeBudget,horizon,complete},observationKey:observableKey(state)});
}

// Keep each prior tree, including unchosen choices and conditional fallbacks.
// The stages are independent replays, not one search charged only the last budget.
export function budgetSeries(input,budgets){
  ok(Array.isArray(budgets)&&budgets.length>0,'missing budgets');
  const stages=[];
  for(const nodeBudget of budgets){
    const prev=stages.at(-1);
    ok(!prev||nodeBudget>prev.diagnostics.nodeBudget,'budgets must increase');
    const next=chooseAction({...input,nodeBudget});
    if(prev)for(const [index,old] of prev.evaluated.entries()){
      const now=next.evaluated[index];
      ok(now.actionId===old.actionId&&now.wait===old.wait&&now.lowerBound>=old.lowerBound&&
        now.upperBound<=old.upperBound,'changed observations or non-nested bounds');
    }
    stages.push(next);
  }
  return Object.freeze(stages);
}
