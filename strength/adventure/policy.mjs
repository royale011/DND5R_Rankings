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
    ok(typeof raw.id==='string'&&raw.id&&!ids.has(raw.id),'duplicate/invalid operator');ids.add(raw.id);
    ok(typeof raw.sourceRef==='string'&&raw.sourceRef,'missing source');
    ok(typeof raw.actor==='string'&&raw.actor&&typeof raw.channel==='string'&&raw.channel,'actor/channel required');
    ok(integer(raw.duration),'invalid duration');
    const a=cp({require:{},throughout:{},cost:{},start:{},failure:{},payment:'start',...raw});
    ok(['start','completion'].includes(a.payment),'unknown payment phase');
    requirement(a.require);requirement(a.throughout);amounts(a.cost);for(const k of Object.keys(a.cost))ok(Object.hasOwn(capacities,k),'unknown paid resource');
    effect(a.start,capacities);effect(a.failure,capacities);
    ok(Array.isArray(a.outcomes)&&a.outcomes.length,'missing forecast is a coverage gap');
    let sum=0;for(const o of a.outcomes){ok(typeof o.probability==='number'&&num(o.probability)&&o.probability>0&&o.probability<=1,'invalid probability');sum+=o.probability;effect(o.effect,capacities);}
    ok(Math.abs(sum-1)<1e-10,'probabilities must sum to one');return a;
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
  const pending=(state.pending??[]).map((p,i)=>{const a=model.operators.find(a=>a.id===p.operatorId);ok(a&&integer(p.due)&&p.due>=state.time,'invalid known pending action');return{serial:i,due:p.due,action:a};});
  const initial={time:state.time,facts:cp(state.facts),resources:cp(state.resources),pending,serial:pending.length};
  const stats={expanded:0,budgetCutoff:false,horizonCutoff:false,cycleCuts:0};
  const legal=(s,a)=>s.time<deadline&&integer(s.time+a.duration)&&meets(s,a.require)&&affordable(s,a)&&!s.pending.some(p=>conflict(a,p.action));
  function heuristic(s){const g=goalValue(s,model.goal),p=Object.entries(model.progress).reduce((v,[k,w])=>v+(s.facts[k]===true?w:0),0);return g+(1-g)*Math.min(.49,p);}
  function signature(s){const n=cp(s);delete n.serial;n.pending.sort((a,b)=>a.due-b.due||a.serial-b.serial).forEach((p,i)=>{p.serial=i;p.action=p.action.id;});return observableKey(n);}
  function search(s,depth,budget,seen){
    if(goalValue(s,model.goal)===1&&!s.pending.length)return{value:1,complete:true};
    if(!budget.n){stats.budgetCutoff=true;return{value:heuristic(s),complete:false};}
    if(!depth){stats.horizonCutoff=true;return{value:heuristic(s),complete:false};}
    const key=signature(s);if(seen.has(key)){stats.cycleCuts++;return{value:heuristic(s),complete:true};}
    const path=new Set(seen);path.add(key);budget.n--;stats.expanded++;
    let best=goalValue(s,model.goal),complete=true;
    if(s.pending.length){let v=0;for(const o of next(s,model,deadline)){const r=search(o.state,depth-1,budget,path);v+=o.probability*r.value;complete&&=r.complete;}best=v;}
    for(const a of model.operators){if(!legal(s,a))continue;const r=search(start(s,a,model),depth-1,budget,path);complete&&=r.complete;best=Math.max(best,r.value);}
    return{value:best,complete};
  }
  const candidates=model.operators.filter(a=>legal(initial,a));
  const roots=[...(initial.pending.length?[null]:[]),...candidates];
  ok(roots.length<=nodeBudget,'budget must inspect each first alternative');
  const allocation=Math.max(1,Math.floor(nodeBudget/Math.max(1,roots.length))),evaluated=initial.pending.length?[]:[{actionId:null,wait:false,predictedValue:goalValue(initial,model.goal),complete:true,expanded:0}];
  for(const a of roots){const b={n:allocation};let r;
    if(a)r=search(start(initial,a,model),horizon-1,b,new Set([signature(initial)]));
    else{let v=0,complete=true;for(const o of next(initial,model,deadline)){const z=search(o.state,horizon-1,b,new Set([signature(initial)]));v+=o.probability*z.value;complete&&=z.complete;}r={value:v,complete};}
    evaluated.push({actionId:a?.id??null,wait:!a,predictedValue:r.value,complete:r.complete,expanded:allocation-b.n});
  }
  const best=[...evaluated].sort((a,b)=>b.predictedValue-a.predictedValue||String(a.actionId??'').localeCompare(String(b.actionId??'')))[0];
  return Object.freeze({kind:'forecast-only',actionId:best?.actionId??null,wait:best?.wait??false,predictedValue:best?.predictedValue??goalValue(initial,model.goal),evaluated,
    diagnostics:{...stats,nodeBudget,horizon,complete:evaluated.every(r=>r.complete)&&!stats.budgetCutoff&&!stats.horizonCutoff},observationKey:observableKey(state)});
}
