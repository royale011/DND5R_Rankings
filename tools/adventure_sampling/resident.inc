// One process per role, level, and paid build. Nothing else shares the Day prototype.
import { createInterface } from 'node:readline';
import assert from 'node:assert/strict';
const input=createInterface({input:process.stdin});
const initial=supplied.jobs;
assert.equal(initial.length,20);
const receipts=[];
let current=0;
for await (const line of input) {
  const {start,end,selected}=JSON.parse(line);
  assert.equal(current,start);
  assert([256,512,1024,2048].includes(end)&&end>start);
  const batch=[];
  for (const [i,task] of initial.entries()) {
    if(selected && !selected.includes(i))continue;
    let resume=receipts[i];
    if (start===0 && i%2===1) {
      const {seed,...prior}=initial[i-1];
      const {seed:second,...rest}=task;
      assert.notEqual(seed,second);
      assert.deepEqual(prior,rest);
      // Replay uses spec.train during the four strategy trials. No result
      // or die from the first confirmation is passed to the second one.
      resume={...receipts[i-1],seed:second};
    }
    const result=evaluate({...task,startAt:start,samples:end-start,resume});
    const row=result.seats.candidate;
    const next={team:task.team,task:task.task,seed:task.seed,policy:row.policy,route:row.routePolicy??null};
    if(resume)assert.deepEqual(next,resume);
    receipts[i]=next;
    batch.push(result);
  }
  current=end;
  process.stdout.write(JSON.stringify(batch)+'\n');
}
