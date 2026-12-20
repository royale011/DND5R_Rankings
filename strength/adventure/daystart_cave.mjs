// Exercise the same clock and wallet guard against the existing DOSI adapter.
// Only observe the native trial, including its smoke and dawn events.
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
import {daybook} from './daystart.mjs';

const {openFungi,playFungi}=await import(pathToFileURL(join(process.argv[2],'adventure/fungi.mjs')));
function run(seed,longRest) {
  const t=openFungi({level:2,seed,gift:'book',longRest});
  const p=t.player;
  const members=Object.fromEntries(p.ids.map(id=>[id,()=>t.party.actors.find(x=>x.id===id).actor]));
  const snapshot=()=>p.ids.map(id=>{
    const a=members[id]();
    return [a.hp,a.hd,...a.slots];
  });
  const evidence=Object.fromEntries(p.ids.map(id=>[id,{source:'carry',witness:'1B.threshold'}]));
  const fresh=record=>daybook({members,evidence:record,now:p.now,wait:s=>p.wait(p.now()+s),snapshot,stock:{}});
  let journal=fresh(evidence);
  let ended=false,entered=false;
  const segments=[],starts=new Map(),seen=new Set();
  const player={...p,restStart(id,kind){
    if(!entered){journal.check('camp');entered=true;}
    p.restStart(id,kind);
    starts.set(id,p.now());
    journal.mark('begin',{id,kind});
  },restFinish(id){
    const who=members[id]();
    const before=journal.close('continued');
    const x=p.restFinish(id);
    assert.equal(x.status,'applied');
    const e=x.event;
    assert.ok(e.id && !seen.has(e.id) && e.completed && e.actorId===id && e.origin==='physical-period'
      && e.kind==='long-rest' && e.recoveryEvidence.period===e.id && e.at===p.now()
      && e.at-starts.get(id)>=28800 && members[id]()===who);
    seen.add(e.id);
    const witness={source:'rest',witness:e.id,eligible:true,completed:true,benefited:true};
    journal=fresh({...evidence,[id]:witness});
    const after=snapshot();
    p.ids.forEach((k,i)=>{
      if(k!==id)assert.deepEqual(after[i],before.states.handoff.state[i]);
    });
    segments.push({id,begin:starts.get(id),at:e.at,receipt:e.id,after,
                   states:before.states,steps:before.steps});
    return x;
  },wait(time){
    const active=p.inCombat();
    p.wait(time);
    if(!ended && active && !p.inCombat()){
      ended=true;
      journal.check('afterFight');
    }
  }};
  const r=playFungi({...t,player},{armor:true});
  assert.deepEqual(r.coverage.executionFaults,[]);
  const data=journal.close(r.giftAt===null?'unresolved':'continued');
  return {seed,longRest,at:r.at,open:r.openedAt,gift:r.giftAt,delivered:r.tarakAt,
    recovered:r.overnight.flatMap(x=>x.recovered.map(y=>[y.actorId,y.at])),
    dead:r.dead,segments,states:data.states,steps:data.steps};
}
for(const seed of JSON.parse(process.argv[3])){
  console.log(JSON.stringify(['available','unavailable'].map(plan=>run(seed,plan))));
}
