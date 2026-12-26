// Structural development checks for the public 1A recovery controller.
// These cases do not estimate success rates or certify a complete adventure day.
import {writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const [address,output]=process.argv.slice(2);
assert(address&&output,'Usage: node ambush-recovery-conditions.mjs EDITION OUTPUT.json');
const {openAmbush,playAmbush}=await import(pathToFileURL(address+'/adventure/ambush.mjs'));
const conditions=[['ordinary',{},{}],['no-rest',{},{rest:false}],['no-bearers',{bearers:false},{}],['too-heavy',{guideWeight:400},{}],['late-second-cart',{secondDelay:86400},{}]];
const rows=[];
for(const level of [1,2])for(const seed of [1,7,12,19,24,26])for(const [condition,options,policy] of conditions){
 const t=openAmbush({level,seed,...options}),actors=t.party.actors.map(x=>x.actor),io=t.party.actors.map(x=>x.io);
 try{
  const r=playAmbush(t,policy),events=t.session.audit();
  assert(t.party.actors.every((x,i)=>x.actor===actors[i]&&x.io===io[i]));
  assert.deepEqual(r.coverage.executionFaults,[]);
  for(const x of t.party.actors){const s=x.io.snapshot().state;assert(s.slots.every((n,i)=>Number.isFinite(n)&&n>=0&&n<=s.maxSlots[i]));}
  if(['no-bearers','too-heavy'].includes(condition))assert.notEqual(r.guide.at,'village');
  if(condition==='late-second-cart')assert.notEqual(r.carts[1].state,'arrived');
  if(condition==='no-rest')assert(!t.party.rests.history().some(e=>e.type==='recovery-applied'&&e.event.kind==='short-rest'));
  rows.push({level,seed,condition,at:r.at,stop:r.controller.stopped,carts:r.carts.map(c=>c.state),guide:r.guide.at,guideDead:r.guide.dead,material:r.coverage.material.map(g=>g.reason),faults:r.coverage.executionFaults});
 }catch(error){rows.push({level,seed,condition,error:String(error),stack:error.stack});}
}
writeFileSync(output,JSON.stringify({address,purpose:'Structural development checks, not rates or held-out confirmation',rows},null,2));
console.log(JSON.stringify({cases:rows.length,errors:rows.filter(r=>r.error),output}));
assert.equal(rows.filter(r=>r.error).length,0);
