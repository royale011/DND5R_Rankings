// Runs only against the isolated, source-built handoff probe. The forecast
// never receives the assessment or the variant that selected the hidden word.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';

const [bundle,first,n]=process.argv.slice(2);
const {run}=await import(pathToFileURL(resolve(bundle,'adventure/live_pilot.mjs')));
assert.ok(Number.isSafeInteger(+first)&&+first>=0&&Number.isSafeInteger(+n)&&+n>0);
const variants={original:{},changed:{changed:true},unknown:{witnessKnowsWord:false},
  difficult:{checkDC:16},closed:{clueExpiresAt:72},short:{clueExpiresAt:73},
  interrupted:{rest:'incomplete'},noRest:{rest:'none'}};
const budgets=[4000,8000,16000];
const digest=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
function summary(r){
  const steps=r.search.decisions;
  assert.ok(!r.search.truncated);
  for(const d of steps){
    assert.ok(d.diagnostics.expanded<=r.search.nodeBudget);
    assert.equal(d.planDigest.length,64);
    assert.ok(d.lowerBound<=d.predictedValue&&d.predictedValue<=d.upperBound);
  }
  return {delivered:r.end.handoff,through:r.end.at,checks:r.checks.length,
    spent:r.events.filter(e=>e.type==='payment'&&e.accepted&&e.payment.cost.spell==='Speak with Dead').length,
    complete:r.search.completeForecastSearch,actions:steps.map(d=>d.actionId),
    trace:digest(steps.map(d=>[d.at,d.actionId,d.observationKey,d.planDigest])),
    choices:digest(steps.map(d=>[d.at,d.actionId,d.observationKey]))};
}
function prefix(before,after,last){
  const i=before.findIndex(d=>d.actionId===last);
  const common=i<0?before.length:i+1;
  assert.deepEqual(after.slice(0,common),before.slice(0,common));
}
for(let seed=+first;seed<+first+(+n);seed++){
  for(const nodeBudget of budgets){
    let base;
    for(const [condition,world] of Object.entries(variants)){
      const r=run({...world,seed,nodeBudget,controller:'search'});
      const steps=r.search.decisions;
      if(condition==='original')base=steps;
      if(condition==='changed')prefix(base,steps,'cleric:word');
      if(condition==='unknown')prefix(base,steps,'cleric:question');
      if(condition==='difficult')prefix(base,steps,'rogue:search');
      if(condition==='interrupted')prefix(base,steps,'cleric:prepare');
      const row=summary(r);
      if(['closed','interrupted','noRest','unknown','changed'].includes(condition))assert.equal(row.delivered,false);
      if(condition==='closed')assert.equal(row.checks,0);
      console.log(JSON.stringify({seed,nodeBudget,condition,...row}));
    }
  }
}
