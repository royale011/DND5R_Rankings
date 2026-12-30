import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
import {bind} from './retry_days.mjs';
import {createHash} from 'node:crypto';
const [dir,spec]=process.argv.slice(2);
const {openParley,times}=await import(pathToFileURL(resolve(dir,'adventure/parley.mjs')));
const {runParleyPlan}=await import(pathToFileURL(resolve(dir,'adventure/parley_policy.mjs')));
for (const {seed,bringBonds} of JSON.parse(spec)){
  const h=openParley({seed});
  const actions=runParleyPlan(h,times,{bringBonds});
  const r=h.report();
  assert.deepEqual(r.objectives.executionFaults,[]);
  const denied=[];
  for (const e of r.notes.filter(n=>n.kind==='reply'&&n.check&&!n.accepted)){
    const goal=e.target==='trade-authority'?'trade':'hostage';
    const decision=bind('4B',goal,'urge');
    const who=e.actor,place=goal==='trade'?'market':'yard',target=e.target+'/'+e.request;
    const last={who,place,target,signal:'failure',sequence:1,at:e.at,action:'urge'};
    const by=times[goal+'-window'];
    const row={who,place,target,now:e.at+6,next:e.at+6,mode:'usual',count:1,same:true,
      pressure:'live',renew:true,available:true,cost:6,changed:false,by,reopenAt:e.at+86400};
    const before=decision(last,row);
    const after=decision(last,{...row,now:row.reopenAt});
    assert.equal(before,'cooldown');assert.equal(after,'out-of-time');
    assert.ok(!actions.some(([t,id,a])=>id===who&&t>e.at&&a.adapterId==='urge'&&
        a.target===e.target&&a.request===e.request&&a.approach==='persuade'));
    denied.push([e.at,who,target,by,before,after]);
  }
  console.log(JSON.stringify({seed,bringBonds,denied,at:h.now(),rankEligible:false,
    votes:r.notes.filter(x=>x.kind==='reply').map(x=>[x.actor,x.target,x.request,x.disposition,!!x.check,x.accepted]),
    evidence:r.objectives.parts.map(x=>[x.id,x.value]),
    hash:createHash('sha256').update(JSON.stringify(h.audit())).digest('hex')}));
}
