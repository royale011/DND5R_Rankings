// Re-run one fixed approach. A missed sortie cannot cancel the appointment
// to search for the map. Only the referee receives final objective facts.
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
const [folder,request]=process.argv.slice(2);
const load=name=>import(pathToFileURL(join(folder,'adventure',name+'.mjs')));
const {openSteadingGuide,MAP}=await load('steading_guide');
const {assessSteadingGuide}=await load('steading_guide_policy');
const {EPOCH}=await load('steading_turns');
const settings=JSON.parse(request);
const t=openSteadingGuide(settings), player=t.player;
const {deadline}=t.session.verificationHeader();
const limit=deadline.at, departure=EPOCH+6600;
const startPoint=structuredClone(t.referee.registry.ground.get(MAP));
const authorized=t.session.verificationHeader().groups['locator-evidence'];
player.prepare();
player.enter();
let sentAt=null;
while(player.active()&&player.now()<limit){
  player.wait(Math.min(limit,player.now()+6));
  if(player.active()&&sentAt===null&&(player.now()>=departure||
     player.view('wizard').observation.visible.local.knowledge.haltedForces.length===2)){
    player.order('wizard',{goal:'explore'});
    sentAt=player.now();
  }
}
const outcome=t.result();
if(!player.active()&&player.now()<limit&&!outcome.coverage.material.length){
  t.session.advanceTo(limit);
}
const assessed=assessSteadingGuide(t);
const audit=t.session.audit();
const signals=audit.filter(e=>e.type==='world'||e.type==='completion').flatMap(e=>
  e.effects.filter(x=>x.kind==='observed'&&['march','locator-receipt','accepted-locator-source','locator-target','locator-evidence'].includes(x.field))
    .map(x=>({event:e.id,at:e.at,...x})));
// Long search phases exceed the maximum JS string length if concatenated.
// Stream the identical JSON array bytes into the digest one event at a time.
function hash(events){
  const result=createHash('sha256').update('[');
  for(const [i,e] of events.entries()){
    if(i)result.update(',');
    result.update(JSON.stringify(e));
  }
  return result.update(']').digest('hex');
}
const holder=t.referee.stock.inventory.inspect(MAP);
const mapChanges=t.referee.stock.inventory.history()
  .filter(e=>e.itemId===MAP||e.ids?.includes(MAP)).map(e=>[e.kind,e.at,e.actionId]);
const closure=audit.filter(e=>e.type==='deadline');
if(assessed.executionFaults.length||outcome.coverage.executionFaults.length||!holder)
  throw Error('invalid Steading episode');
const trace={settings,limit,sentAt,at:outcome.at,stop:outcome.state.stopReason,actions:audit.length,
  eventsSha256:hash(audit),closed:closure.length===1&&closure[0].at===limit,
  forces:outcome.state.forces,receipt:outcome.state.mapReceipt,
  atClose:{authorized,startPoint,point:t.referee.registry.ground.get(MAP)??null,
           changes:mapChanges,opened:outcome.state.mapOpened,holder:holder.holder,alive:holder.alive},
  recorded:signals,material:outcome.coverage.material,assessed};
console.log(JSON.stringify(trace));
