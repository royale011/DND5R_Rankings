// One native Session and the previous operators, including their actual posts.
// No branch reads an unobserved death, the referee's clock of the next sortie,
// or a result label when issuing an order.
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const [folder,raw]=process.argv.slice(2), spec=JSON.parse(raw);
const load=name=>import(pathToFileURL(resolve(folder,'adventure',name+'.mjs')));
const {openSteadingGuide}=await load('steading_guide');
const {doctrine,brief}=await load('road_camp');
const {attach}=await load('formation');
const {seed,scenario}=spec.q;
const t=openSteadingGuide({seed,...scenario}), p=t.player;
const plan=attach(t.day,seed,'3A','post');
const reg=t.referee.registry;
const history=reg.history, moves=[];
const digest=a=>createHash('sha256').update(JSON.stringify(a)).digest('hex');
function party(){return t.party.actors.map(({id,actor:a})=>[id,a.hp,!!a.dead,!!a.stable,a.slots.slice()]);}
function snap(){return {at:p.now(),actors:party(),history:digest(history),ledger:structuredClone(plan.ledger)};}
function issue(){
  for(const id of ['warlock','rogue']){
    const view=p.view(id).observation.visible.local;
    if(!doctrine(spec.plan,p.knowsRoad(id),view))continue;
    p.order(id,{watchPoint:'junction2'});
    moves.push({id,at:p.now(),heard:p.knowsRoad(id),seen:view.knowledge.haltedForces,point:view.own.point});
  }
}
p.prepare(brief(spec.info));
issue();
p.enter();
const message=t.referee.conversation();
if(spec.briefOnly){console.log(JSON.stringify({message,moves}));process.exit(0);}
let dispatched=null, prefix,mark;
const now=()=>p.now();
const deadline=14430;
function search(){
   const w=p.view('wizard').observation.visible.local;
   if(w.own.able&&(now()>=10230||w.knowledge.haltedForces.length===2)){
     p.order('wizard',{goal:'explore'});
     dispatched=now();
   }
}
while(p.active()&&now()<deadline){
  p.wait(Math.min(deadline,now()+6));
  if(p.active()&&now()===4530){issue();prefix=snap();}
  if(p.active()&&dispatched===null)search();
  if(now()===10230){mark=snap();}
}
const x=t.result(),gaps=x.coverage.material.map(e=>e.reason);
assert.deepEqual(x.coverage.executionFaults,[]);
assert.ok(!x.coverage.rankEligible);
const changes=t.referee.stock.inventory.history().filter(e=>e.itemId==='d33-rift-map'||e.ids?.includes('d33-rift-map')).map(e=>[e.kind,e.at,e.actorId,e.actionId]);
const report={at:x.at,history:digest(history),actors:party(),forces:x.state.forces,changes,
  receipt:x.state.mapReceipt,stop:x.state.stopReason??null,gaps};
const walks=history.filter(e=>e.action==='movement'&&['rogue','warlock'].includes(e.id)&&e.to[1]>150&&e.to[0]>620&&e.at<10230);
for(const m of walks)assert.ok(m.feet>0&&m.cost+1e-6>=m.feet&&m.cost<=m.budget+1e-6);
const evidence={message,moves,dispatched,walks:walks.map(z=>[z.at,z.id,z.feet,z.cost,z.budget]),
  medical:reg.medical.filter(z=>!z[3]&&z[0]<9780),prefix,mark,report};
console.log(JSON.stringify({spec,...evidence,rankEligible:false}));
