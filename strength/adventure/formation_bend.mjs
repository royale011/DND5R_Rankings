import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const [root,raw]=process.argv.slice(2);
const load=s=>import(pathToFileURL(resolve(root,'adventure',s+'.mjs')));
const {openMountain,playMountain}=await load('mountain');
const {attach}=await load('formation');
const digest=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const q=JSON.parse(raw);
const records={};let baseline;
for(const mode of ['single','post','look','again']){
  process.env.MOUNTAIN_WAIT=mode;
  const t=openMountain({seed:q.seed,...q.scenario});
  const log=attach(t.day,q.seed,q.site,mode==='single'?'single':'post');
  const r=playMountain(t,{until:480});
  const a=t.referee.registry.history;
  assert.deepEqual(r.coverage.executionFaults,[]);
  const decisions=a.filter(v=>v.action==='bend');
  const first=a.findIndex(v=>v.action==='bend');
  const windows=a.filter(v=>['injury','hp-restored','stable-recovery-scheduled','withdrew','lift','set-down','first-aid'].includes(v.action));
  const aid=a.filter(v=>v.action==='hp-restored');
  const at=a.flatMap((e,i)=>e.action==='movement'&&e.to>=92.5&&e.to<=100&&e.feet>0?
     [e.id,...e.passengers].map(who=>[who,e.at,e.to,i]):[]);
  const entrants=new Set(at.map(v=>v[0]));
  const steps=a.filter(e=>e.action==='movement');
  for(const m of steps)assert.ok(m.feet>=0&&m.cost+1e-7>=m.feet&&m.cost<=m.budget+1e-7);
  for(const arrival of Object.keys(r.state.reached))assert.ok(entrants.has(arrival));
  const later=a.findLastIndex(v=>v.action==='bend');
  const final=r.actors.map(x=>[x.id,x.hp,!!x.dead,!!x.stable,x.physicalPoint]);
  const moved=decisions.map(v=>a.find(e=>e.action==='movement'&&e.id===v.id&&e.at===v.at));
  const payments=t.session.audit().filter(v=>v.type==='native-step'&&v.payments?.length)
    .flatMap(v=>v.payments.map(w=>[v.at,w.actorId,w.spell,w.rank]));
  assert.equal(payments.filter(v=>['Healing Word','Cure Wounds'].includes(v[2])).length,aid.length);
  const fail=r.actors.some(v=>v.dead);
  const opened=entrants.size===4;
  const out=r.objectives.withdrawal.met===true;
  const possible=!fail&&!out;
  if(out)assert.ok(opened&&final.every(t=>t[4][0]<=20&&!t[2]&&(t[1]>0||t[3])));
  records[mode]={at:r.at,final,alarms:r.state.alarm,departed:r.state.departed,
    health:windows,receipts:payments,move:moved,decision:decisions,
    crossed:at,remaining:r.state.npcs.filter(x=>x.hp>0).map(x=>x.id),
    opened,out,possible,dead:final.filter(v=>v[2]).length,
    low:(+opened + +out)*50,high:((opened||!fail?1:0)+(out||possible?1:0))*50,
    stop:r.state.stopReason,gaps:r.coverage.material.map(z=>z.reason),
    history:digest(a),order:log.ledger,prior:digest(first<0?a:a.slice(0,first)),step:first,
    last:later<0?null:a[later].at};
  if(mode==='post'||mode==='single')assert.equal(first,-1);
  if(mode==='look'||mode==='again'){
    const base=records.post;
    assert.deepEqual(log.ledger,base.order);
    if(!decisions.length)assert.equal(digest(a),base.history);
    else assert.equal(digest(a.slice(0,first)),digest(baseline.slice(0,first)));
  }
  if(mode==='post')baseline=a;
}
console.log(JSON.stringify({q,records,rankEligible:false}));
