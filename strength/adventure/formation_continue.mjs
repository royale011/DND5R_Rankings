import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const [site,program,raw]=process.argv.slice(2);
const q=JSON.parse(raw);
const load=name=>import(pathToFileURL(resolve(program,'adventure',name+'.mjs')));
const [engine,setup,start]=site==='1E'?['mountain','openMountain','playMountain']:['steading_guide','openSteadingGuide','playSteadingGuide'];
const kit=await load(engine);
const t=kit[setup]({seed:q.seed,...q.scenario});
const plan=(await load('formation')).attach(t.day,q.seed,site,q.arm);
const hash=()=>createHash('sha256').update(JSON.stringify(t.referee.registry.history)).digest('hex');
const members=()=>t.party.actors.map(({id,actor:a})=>[id,a.hp,!!a.dead,!!a.stable,a.slots.slice()]);
const initial=kit[start](t,q.choice);
const prefix={at:initial.at,actors:members(),history:hash(),ledger:structuredClone(plan.ledger)};
const p=t.player;
let sent=null;
if(site==='3A'){
  // As in the existing D33 runner, don't require two interceptions
  // before the scheduled search party can leave.
  let chosen=initial.state.forces.every(f=>f.halted)&&p.view('wizard').observation.visible.local.knowledge.haltedForces.length===2;
  const {EPOCH}=await load('steading_turns');
  const until=EPOCH+10800;
  while(p.active()&&p.now()<until){
    p.wait(Math.min(until,p.now()+6));
    if(p.active()&&!chosen&&(p.now()>=EPOCH+6600||p.view('wizard').observation.visible.local.knowledge.haltedForces.length===2)){
      p.order('wizard',{goal:'explore'});sent=p.now();chosen=true;
    }
  }
}else{
  while(p.inCombat()&&p.now()<480)p.wait(p.now()+1);
}
const r=t.result();
assert.deepEqual(r.coverage.executionFaults,[]);
const summary={at:r.at,gaps:r.coverage.material.map(g=>g.reason),actors:members(),stop:r.state.stopReason,
  rounds:r.state.lastRound??r.state.round,history:hash()};
if(site==='3A'){
 const item=t.referee.stock.inventory.inspect('d33-rift-map');
 const changes=t.referee.stock.inventory.history().filter(e=>e.itemId==='d33-rift-map'||e.ids?.includes('d33-rift-map')).map(e=>[e.kind,e.at,e.actionId]);
 Object.assign(summary,{sent,receipt:r.state.mapReceipt,opened:r.state.mapOpened,holder:item.holder,changes,alive:item.alive,
   forces:r.state.forces,positions:r.state.pcs.map(x=>[x.id,x.point,x.node]),alarm:r.state.alarm,actions:t.referee.registry.history.length,
   orderEvents:t.referee.registry.history.filter(z=>['passed-last-intercept','dispatch-authorized','actual gate departure'].includes(z.action))});
}else{
 Object.assign(summary,{crossed:r.state.crossed,reached:r.state.reached,exited:r.state.departed,inside:r.state.entryClock,
   escape:r.objectives.withdrawal.met,positions:r.actors.map(z=>[z.id,z.at,z.physicalPoint]),alarm:r.state.alarm,
   entry:t.referee.registry.history.filter(z=>z.action==='movement'&&z.to>=92.5).map(z=>[z.at,z.id,z.to,z.passengers])});
}
console.log(JSON.stringify({q,prefix,summary,rankEligible:false}));
