import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const [site,parent,group,atGroup,body]=process.argv.slice(2);
const choices=JSON.parse(body);
const files={
  '1E':['mountain','openMountain','playMountain'],
  '3A':['steading_guide','openSteadingGuide','playSteadingGuide'],
  '3E':['ritual_escape','openEscape','playEscape'],
};
const load=(base,name)=>import(pathToFileURL(resolve(base,'adventure',name+'.mjs')));
const digest=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
async function run(q,arm){
  const [file,init,play]=files[site];
  const root=arm==='old'?parent:arm==='clock'?atGroup:group;
  const { [init]:create,[play]:act}=await load(root,file);
  const t=create({seed:q.seed,...q.scenario});
  const ref=arm==='old'?null:(await load(root,'formation')).attach(t.day,q.seed,site,arm);
  const x=act(t,q.choice);
  assert.deepEqual(x.coverage.executionFaults??x.assessment?.executionFaults,[]);
  assert.equal(x.coverage.rankEligible,false);
  const actors=t.party.actors.map(({id,actor:a})=>[id,a.hp,!!a.dead,!!a.stable,a.slots.slice()]);
  const evidence={at:x.at,actors,gaps:x.coverage.material.map(z=>z.reason)};
  if(site==='3E'){
    const audit=t.session.audit();
    const admitted=audit.find(e=>e.effects?.some(z=>z.field==='custody'&&z.value==='admitted-at-safety'));
    const rite=audit.find(e=>e.effects?.some(z=>z.field==='portal'&&z.value==='summoning-completed'));
    const hc=audit.filter(e=>e.type==='completion'&&e.payment?.claim==='ritual-own-turn');
    const attested=hc.map(e=>[e.boundary.round,e.actorId,e.at]);
    const claims=new Set(attested.map(([r,id])=>r+'/'+id));
    assert.equal(claims.size,attested.length);
    for(const r of x.rounds){
      assert.deepEqual(r.chants,attested.filter(x=>x[0]===r.round).map(x=>x[1]));
    }
    const movements=audit.filter(e=>e.effects?.some(o=>o.subject==='harper-guide'||o.subject==='prisoner-1'));
    const transfer=audit.find(e=>e.type==='completion'&&e.effects?.some(o=>o.field==='custody'&&o.value==='harper-guide'));
    const phases=movements.map(m=>[m.at,m.type,m.effects.map(o=>o.value).filter(Boolean).slice(0,2)]);
    Object.assign(evidence,{parts:Object.fromEntries(x.assessment.parts.map(p=>[p.id,p.value])),
      summoned:x.state.summoned,attempt:x.state.started,escort:x.state.escortDefeated,
      taken:transfer?.at??null,atGoal:admitted?.at??null,atRite:rite?.at??null,entered:t.session.audit().find(e=>e.type==='native-reservation'&&e.zone==='temple')?.at??null,steps:phases,rounds:x.rounds,attested});
  }else if(site==='1E'){
    const log=t.referee.registry.history;
    Object.assign(evidence,{phase:x.state.phase,stop:x.state.stopReason,entry:x.state.entryClock,
      crossed:x.state.crossed,reached:x.state.reached,exited:x.state.departed,
      escape:x.objectives.withdrawal.met,threshold:x.objectives.entrance.met,
      atEnd:x.actors.map(m=>[m.id,m.at,m.physicalPoint]),alarm:x.state.alarm,relay:x.state.relay,
      history:digest(log),rounds:x.state.lastRound});
  }else{
    Object.assign(evidence,{forces:x.state.forces,receipt:x.state.mapReceipt,done:x.state.done,
      stop:x.state.stopReason,alarm:x.state.alarm,rounds:x.state.round,history:digest(t.referee.registry.history)});
  }
  return {evidence,order:ref?.ledger??[]};
}
for(const q of choices){
  const rows={};
  for(const arm of q.arms)rows[arm]=await run(q,arm);
  if(rows.old)assert.deepEqual(rows.old.evidence,rows.copy.evidence);
  console.log(JSON.stringify({q,rows,rankEligible:false}));
}
