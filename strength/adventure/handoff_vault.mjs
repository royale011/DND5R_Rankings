// Measure exchanging the method and the key separately. The controller
// can ask only for choices from the current holder or listener.
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const [dir,raw]=process.argv.slice(2);
const load=s=>import(pathToFileURL(resolve(dir,s+'.mjs')));
const {openDoomvault}=await load('doomvault');
const {reachLaboratory,returnToOutpost,deliverRoute}=await load('doomvault_approach_policy');
const {chooseOne}=await load('doomvault_policy');
const W='wizard',A='warlock',C='cleric',key='rebel-key';
const hash=value=>createHash('sha256').update(JSON.stringify(value)).digest('hex');
const carries=(v,which)=>v.visible.held.includes(which);
const c=f=>f.predicate==='reportedClaim'?f.value:f;
const knows=(v,n)=>v.facts.some(f=>c(f).subject==='black-gates'&&c(f).predicate===n&&c(f).value===true);
const role=(v,gate)=>({at:v.now,location:v.visible.at,alive:v.own.state.hp>0,
  holds:carries(v,key),how:knows(v,'black-gate-nature'),why:knows(v,'need-disruption'),
  rim:v.visible.gates.some(g=>g.id===gate)});
const select=(p,id,op,q={})=>chooseOne(p,id,d=>d.adapterId===op&&Object.entries(q).every(([k,v])=>d[k]===v));
function explain(p){
 return chooseOne(p,W,d=>{
   if(d.adapterId!=='report'||d.to!==A)return false;
   const sources=p.view(W).facts.filter(f=>d.factIds.includes(f.id)).map(c);
   return sources.length===2&&sources.some(f=>f.predicate==='need-disruption')&&sources.some(f=>f.predicate==='black-gate-nature');
 });
}
function gateWork(p,name,kind,record){
 const ask=p.view(W),answer=p.view(A);
 const volunteer=answer.own.state.hp>0&&answer.visible.at===ask.visible.at;
 const skilled=(kind==='key'||kind==='voice')&&name==='g31';
 const risk=kind==='relieve'&&ask.own.state.hp*2<=ask.own.state.maxHp&&
   answer.own.state.hp*2>answer.own.state.maxHp;
 const id=(skilled||risk)&&volunteer?A:W;
 const phase={name,id,sequence:[],attempts:[]};
 const give=(a,b)=>select(p,a,'give',{item:key,target:b});
 const seen=reason=>phase.sequence.push([reason,role(p.view(id),name)]);
 record.push(phase);seen('initial');
 if(id===A){
    if(kind==='key'){give(W,A);seen('key');}
    if(!knows(p.view(A),'need-disruption')||!knows(p.view(A),'black-gate-nature')){
       explain(p);seen('voice');
    }
    if(!carries(p.view(A),key)){give(W,A);seen('key');}
 }
 const current=()=>p.view(id);
 const info=role(current(),name);
 if(!info.rim||!info.holds||!info.how||!info.why)phase.stop='unavailable';
 if(!phase.stop&&kind!=='solo'){
    phase.support=!!select(p,C,'cast-dispel-magic',{target:name,route:'slot',rank:3});
 }
 let worst=0;
 while(!phase.stop){
    const a=current();
    if(a.facts.some(f=>f.subject===name&&f.predicate==='disrupted')){phase.stop='confirmed';break;}
    if(a.own.state.hp<=worst){phase.stop='reassess';break;}
    const start=a.own.state.hp;
    const action=select(p,id,'disrupt',{gate:name});
    if(!action){phase.stop='not offered';break;}
    const b=current(),loss=start-b.own.state.hp;
    const confirmed=b.facts.some(f=>f.subject===name&&f.predicate==='disrupted');
    phase.attempts.push([b.now,start,b.own.state.hp,confirmed]);
    worst=Math.max(loss,worst);
    if(!confirmed&&loss<=0)phase.stop='undisclosed';
    assert.ok(phase.attempts.length<64);
 }
 // Losing the caster does not automatically delete the key. Observed
 // collapse permits one emergency sequence. No retry from unconsciousness.
 if(!current().own.state.hp){
    phase.down=p.result().at;
    const watcher=p.view(C);
    if(watcher.visible.people.some(t=>t.id===id&&!t.conscious)){
      phase.healed=!!chooseOne(p,C,v=>v.attempts.filter(d=>d.adapterId==='cast-healing-word'&&
       d.route==='slot'&&d.target===id).sort((a,b)=>a.rank-b.rank)[0]);
    }
    if(!carries(p.view(W),key))phase.recovered=!!select(p,W,'take',{item:key});
    phase.up=!!current().own.state.hp;
 }
 if(id===A&&carries(p.view(A),key)){
    give(A,W);seen('return');
 }
 return carries(p.view(W),key)&&!!current().own.state.hp;
}
function trial(q){
 const day=openDoomvault({seed:q.seed,level:q.level,approach:'full'}),p=day.player;
 const actors=()=>day.party.actors.map(m=>[m.id,m.actor.hp,m.actor.slots.slice()]);
 let stop=reachLaboratory(p);
 const start={at:p.result().at,actors:actors(),log:hash(day.session.audit()),cause:stop};
 const phases=[];
 if(!stop){
   if(!gateWork(p,'g31',q.kind,phases))stop='holder unavailable';
   else if(!returnToOutpost(p))stop='outpost';
   else if(!gateWork(p,'g33',q.kind,phases))stop='holder unavailable';
   else stop=deliverRoute(p);
 }
 const r=day.result(),audit=day.session.audit();
 assert.deepEqual(r.coverage.execution.executionFaults,[]);
 const receipts=audit.filter(e=>e.type==='completion'&&e.at>=start.at&&['give','report','disrupt','cast-dispel-magic','take','cast-healing-word','open-black','cross-black','return-gatehouse','entry-circle'].includes(e.adapterId))
    .map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.actionId,e.declaration?.target??e.declaration?.to??e.declaration?.gate??null,e.declaration?.item??null,e.declaration?.rank??null]);
 const rolls=r.checks.filter(e=>e.operation==='disrupt').map(e=>[e.at,e.actor,e.gate,e.modifier,e.floor,e.faces,e.advantage,e.total]);
 assert.equal(receipts.filter(a=>a[2]==='disrupt').length,rolls.length);
 const moved=r.approachEvidence.receipt;
 const active=r.keys.find(x=>x.id===key);
 return {q,start,phases,stop,at:r.at,actors:actors(),receipts,rolls,
    alert:r.alerts,halted:r.nodes,passed:!!moved,reusable:r.reusable,proof:moved??null,
    key:active.position,stamp:hash(audit),rankEligible:false};
}
for(const q of JSON.parse(raw))console.log(JSON.stringify(trial(q)));
