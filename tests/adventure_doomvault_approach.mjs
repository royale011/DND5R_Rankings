import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const edition=pathToFileURL(process.argv[2]+'/');
const {openDoomvault}=await import(new URL('doomvault.mjs',edition));
const {chooseOne,walkTo}=await import(new URL('doomvault_policy.mjs',edition));
const {playApproach,reachLaboratory,enterOutpost}=await import(new URL('doomvault_approach_policy.mjs',edition));
const open=(options={})=>openDoomvault({approach:'full',seed:3,...options});
const op=(id,fields={})=>d=>d.adapterId===id&&Object.entries(fields).every(([k,v])=>d[k]===v);
const one=(s,id,action,args)=>chooseOne(s.player,id,op(action,args));
const walk=(s,id,to)=>assert(walkTo(s.player,id,to),`${id} could not walk to ${to}`);
const at=(s,id)=>s.player.view(id).visible.at;
const part=(r,id)=>r.localOutcome.parts.find(p=>p.id===id);
const outcome=(s,id)=>part(s.result(),id).value;
const clean=s=>assert.deepEqual(s.result().coverage.execution.executionFaults,[]);
const key=(s,id='rebel-key')=>s.result().keys.find(k=>k.id===id);
const turnOK=(s,id,action,args)=>assert(one(s,id,action,args),`${id} could not ${action}`);
const reading=(subject,field,value)=>({kind:'observed',subject,field,value});
const commits=(s,id)=>s.session.audit().filter(e=>e.type==='completion'&&e.adapterId===id);
let count=0;
function test(name,f){f();console.log('ok',++count,name);}
function local(s,options={}){assert.deepEqual(playApproach(s.player,{deliver:false,...options}),{stopped:null,failed:[]});clean(s);}
function sendScouts(s){
  turnOK(s,'follow-lead','interview',{target:'syranna'});
  for(const id of ['follow-lead','follow-partner'])turnOK(s,id,'entry-circle');
}

test('full route uses the same bodies, IO, paid casts, independent checks and actual follow-up transit',()=>{
  const s=open(), actors=s.party.actors.map(m=>[m.actor,m.io]),wizard=actors[0][0],cleric=actors[1][0];
  const ws=wizard.slots.slice(),cs=cleric.slots.slice();
  assert.equal(s.result().history.some(x=>x.kind==='first-exposure'),false);
  assert.deepEqual(playApproach(s.player),{stopped:null,failed:[]});clean(s);
  const r=s.result(), audit=s.session.audit();
  assert.deepEqual([...r.nodes].sort(),['g31','g33']);
  assert.equal(part(r,'nodes').value,1);assert.equal(part(r,'follow-up').value,true);
  assert.equal(r.localOutcome.status,'pending');assert.equal(r.localOutcome.scorable,false);assert.equal(r.localOutcome.value,null);
  assert.equal(r.cardAssessment.scorable,false);assert.equal(r.cardAssessment.value,null);
  assert(r.cardAssessment.parts.every(p=>p.reasons.includes('unfinished horizon')));
  assert(!audit.some(e=>e.type==='deadline'));
  const disables=commits(s,'disrupt').filter(e=>e.effects.some(o=>o.field==='power'));
  assert.equal(disables.length,2);assert.notEqual(disables[0].actionId,disables[1].actionId);
  for(const [gate,node] of [['g31','node2'],['g33','node1']]){
    const e=disables.find(e=>e.declaration.gate===gate);
    assert.deepEqual(e.effects,[reading(node,'power','disabled')]);
    assert.equal(e.channel,'main');assert(e.information.some(x=>x.dc===15&&x.roll.total>=x.dc));
  }
  assert.equal(part(r,'nodes').witness,disables.at(-1).id);
  const verified=audit.find(e=>e.id===part(r,'follow-up').witness);
  assert.equal(verified.type,'world');assert(verified.effects.some(x=>x.subject==='follow-up'&&x.field==='received'&&x.value==='usable-route'));
  const transit=commits(s,'cross-black').filter(e=>e.declaration.portal===r.approachEvidence.receipt.portal);
  assert.deepEqual(transit.map(e=>e.actorId).sort(),['follow-lead','follow-partner']);
  assert(transit.every(e=>e.changes.some(x=>x.id===e.actorId&&x.from==='g33-rim'&&x.at==='g31-rim')));
  assert(audit.indexOf(transit.at(-1))<audit.indexOf(verified));
  assert.equal(r.alerts.project,1);assert.equal(r.alerts.book,0);
  assert(r.history.some(x=>x.kind==='first-exposure'&&x.by==='thayan33'));
  assert(r.history.some(x=>x.kind==='guard-action'&&x.actor==='thayan33'));
  assert(r.history.some(x=>x.kind==='guard-move'&&['evoker','apprentice-cell'].includes(x.actor)));
  assert(r.history.some(x=>x.kind==='phaia-bargain'));assert(r.damage.some(h=>h.id==='phaia'&&h.amount>0));
  assert.equal(r.positions.find(x=>x.id==='kelson').hp,4);
  assert.equal(key(s,'key-33').position.holder,null);assert.equal(key(s,'key-33').position.at,'post33');
  assert(wizard.slots[4]<ws[4]);assert.equal(cleric.slots[0],cs[0]-1);
  assert.equal(cleric.slots[2],cs[2]-2);assert(r.checks.some(x=>x.operation==='disrupt'&&x.gate==='g31'&&x.advantage));
  s.party.actors.forEach((m,i)=>{assert.equal(m.actor,actors[i][0]);assert.equal(m.io,actors[i][1]);});
  assert.equal(r.approachEvidence.receipt.custodian,'follow-lead');
  assert.deepEqual(r.approachEvidence.crossings.filter(x=>x.portal===r.approachEvidence.receipt.portal).map(x=>x.id).sort(),['follow-lead','follow-partner']);
  assert.equal(key(s).position.holder,'follow-lead');
  assert.equal(at(s,'follow-lead'),'g31-rim');assert.equal(at(s,'follow-partner'),'g31-rim');
  assert.deepEqual(s.result().localOutcome,r.localOutcome);assert.deepEqual(s.session.audit(),audit);

  turnOK(s,'follow-lead','give',{item:'rebel-key',target:'follow-partner'});
  assert.equal(key(s).position.holder,'follow-partner');assert.equal(outcome(s,'follow-up'),false);
  assert.deepEqual(s.result().approachEvidence.receipt,r.approachEvidence.receipt);
  turnOK(s,'follow-partner','give',{item:'rebel-key',target:'follow-lead'});
  assert.equal(outcome(s,'follow-up'),true);
  turnOK(s,'follow-lead','return-gatehouse',{key:'rebel-key'});
  assert(s.result().gateEvents.some(x=>x.kind==='portal-closed'&&x.portal===r.approachEvidence.receipt.portal));
  assert.equal(outcome(s,'follow-up'),true); // permission to open again, not a forever-open portal
  walk(s,'cleric','area33');s.player.waitRound();
  s.player.rest(['cleric']);s.player.rest(['cleric']);
  assert.equal(s.result().alerts.physicalExitOpen,false);
  const end=s.finish();clean(s);
  assert.equal(end.localOutcome.status,'verified');assert.equal(end.localOutcome.value,1);
  assert.deepEqual(end.localOutcome.parts.map(p=>[p.id,p.weight,p.value]),[['nodes',[90,1],1],['follow-up',[10,1],true]]);
  assert.equal(end.cardAssessment.scorable,false);assert.equal(end.cardAssessment.value,null);
  assert(end.cardAssessment.parts.every(p=>p.reasons.length&&!p.reasons.includes('unfinished horizon')));
});

test('each gate can be left active independently; two nodes do not imply a receipt',()=>{
  for(const [options,gate] of [[{firstNode:false},'g31'],[{secondNode:false},'g33']]){
    const s=open();local(s,options);assert.deepEqual(s.result().nodes,[gate]);
    assert.equal(outcome(s,'nodes'),0.5);assert.equal(outcome(s,'follow-up'),false);
  }
  const s=open();local(s);assert.equal(outcome(s,'nodes'),1);assert.equal(outcome(s,'follow-up'),false);
});

test('real rest raises project alert, moves living guards, and level 3 closes only the backup exit',()=>{
  const s=open();assert.equal(s.result().alerts.project,0);s.player.rest(['cleric']);
  assert.equal(s.result().alerts.project,1);assert.equal(s.result().approachEvidence.merged,false);
  assert(!s.result().history.some(x=>x.kind==='first-exposure')); // resting is not being seen
  s.player.rest(['cleric']);let r=s.result();
  assert.equal(r.alerts.project,2);assert.equal(r.approachEvidence.merged,true);
  assert.equal(r.positions.find(x=>x.id==='thayan35').at,'area33');assert.equal(r.positions.find(x=>x.id==='troll35').at,'post35');
  assert(r.history.some(x=>x.kind==='guard-move'&&x.from==='shard-middle'&&x.to==='area34'));
  s.player.rest(['cleric']);r=s.result();
  assert.equal(r.restReceipts.length,3);assert.equal(r.alerts.book,0);assert.equal(r.alerts.physicalExitOpen,false);
  assert.equal(one(s,'wizard','physical-exit'),null);
  turnOK(s,'wizard','interview',{target:'syranna'});turnOK(s,'wizard','entry-circle');
  assert.equal(at(s,'wizard'),'g33-rim');assert.equal(s.result().alerts.project,3);clean(s);
});

test('shard dwell time and resetting are real; an unbargained Phaia moves away with her own key',()=>{
  const s=open();assert.equal(enterOutpost(s.player),null);walk(s,'rogue','area33');walk(s,'rogue','area34');
  const t=s.result().at;s.advance(t+6);assert(!s.result().history.some(x=>x.kind==='shard-storm'));
  s.advance(t+7);assert(s.result().history.some(x=>x.kind==='shard-storm'&&x.saves.some(q=>q.id==='rogue'&&q.stat==='dex'&&q.dc===15)));
  assert(s.result().damage.some(x=>x.id==='rogue'&&x.type==='piercing'&&x.at===t+7));
  walk(s,'rogue','area33');s.advance(s.result().at+12);assert.equal(s.result().approachEvidence.stormAt,null);clean(s);
  const f=open();assert.equal(reachLaboratory(f.player,{waitForFlight:true}),'Phaia no longer visible');
  assert.equal(at(f,'phaia'),'area32');assert.equal(key(f,'phaia-key').position.holder,'phaia');
  assert.equal(f.result().approachEvidence.pact,null);assert(!f.player.view('wizard').facts.some(x=>x.value?.predicate==='need-disruption'));clean(f);
});

test('urn contact uses the selected save; divided knowledge/custody prevents either PC from operating the gate',()=>{
  const s=open();assert.equal(reachLaboratory(s.player),null);
  turnOK(s,'wizard','give',{item:'rebel-key',target:'cleric'});
  assert.equal(key(s).position.holder,'cleric');
  for(const id of ['wizard','cleric'])assert.equal(one(s,id,'disrupt',{gate:'g31'}),null);
  assert(s.player.view('wizard').facts.some(x=>x.value?.predicate==='need-disruption'));
  assert(!s.player.view('cleric').facts.some(x=>x.value?.predicate==='need-disruption'));
  turnOK(s,'wizard','report',{to:'cleric'});assert(s.referee.gates.canDisrupt('cleric','g31'));
  walk(s,'rogue','area31');walk(s,'rogue','lab-urns');
  let chosen=false;
  s.player.turn('rogue',v=>{
    if(chosen)return null;
    const offers=v.attempts.filter(op('2e-touch-urn'));
    assert.deepEqual(offers.map(d=>d.stat).sort(),['con','wis']);
    chosen=true;
    return offers.find(d=>d.stat==='con');
  });
  const u=s.result().approachEvidence.urns.at(-1);assert.equal(u.id,'rogue');assert.equal(u.check.dc,17);assert.equal(u.check.stat,'con');
  assert.equal(u.check.passed,false);assert(u.necrotic>=3&&u.necrotic<=18);
  assert(s.player.view('rogue').visible.paralyzed);s.advance(s.result().at+60);assert(!s.player.view('rogue').visible.paralyzed);
  turnOK(s,'cleric','disrupt',{gate:'g31'});
  assert.equal(commits(s,'disrupt').at(-1).actorId,'cleric');clean(s);
});

test('paid Dispel expires in a minute; the scout portal survives time but not the opener leaving',()=>{
  const s=open();local(s);
  turnOK(s,'cleric','cast-dispel-magic',{target:'g33',route:'slot',rank:3});
  const t=s.result().gateEvents.filter(x=>x.kind==='dispel-applied').at(-1).at;
  s.advance(t+60);assert(s.referee.gates.advantage('g33'));s.advance(t+61);assert(!s.referee.gates.advantage('g33'));
  turnOK(s,'wizard','return-gatehouse',{key:'rebel-key'});turnOK(s,'wizard','give',{item:'rebel-key',target:'follow-lead'});
  sendScouts(s);turnOK(s,'follow-lead','open-black',{gate:'g33',to:'g31'});
  s.advance(s.result().at+61); // the Dispel window does not govern this portal
  turnOK(s,'follow-partner','cross-black',{gate:'g33'});assert.equal(at(s,'follow-partner'),'g31-rim');assert.equal(outcome(s,'follow-up'),false);
  turnOK(s,'follow-lead','return-gatehouse',{key:'rebel-key'});assert(s.result().gateEvents.some(x=>x.kind==='portal-closed'&&x.creator==='follow-lead'));
  turnOK(s,'follow-lead','entry-circle');assert.equal(one(s,'follow-lead','cross-black',{gate:'g33'}),null);
  assert.equal(outcome(s,'follow-up'),false);assert.equal(outcome(s,'nodes'),1);clean(s);
});

test('a later delivery does not retroactively qualify an earlier transit on the PCs’ portal',()=>{
  const s=open();local(s);turnOK(s,'wizard','return-gatehouse',{key:'rebel-key'});sendScouts(s);
  turnOK(s,'wizard','entry-circle');turnOK(s,'wizard','open-black',{gate:'g33',to:'g31'});
  for(const id of ['follow-lead','follow-partner','wizard'])turnOK(s,id,'cross-black',{gate:'g33'});
  assert(s.result().approachEvidence.crossings.every(x=>x.custodian==='wizard'&&x.key===null));
  turnOK(s,'wizard','give',{item:'rebel-key',target:'follow-lead'});assert.equal(key(s).position.holder,'follow-lead');
  assert(s.result().keyReceipts.some(x=>x.actor==='follow-lead'));assert.equal(s.result().approachEvidence.receipt,null);
  assert.equal(outcome(s,'follow-up'),false);clean(s);
});

test('pending diagnostics are read-only; an exchange ending at the cutoff is not a completed briefing',()=>{
  const before=open({horizon:60}), s=open({horizon:60});
  before.advance(53);s.advance(54);
  assert.equal(part(s.result(),'nodes').value,0);assert.equal(part(s.result(),'follow-up').value,false);
  turnOK(before,'wizard','interview',{target:'syranna'});
  assert.equal(commits(before,'interview').length,1);assert(before.result().entryGrants.includes('wizard'));clean(before);
  turnOK(s,'wizard','interview',{target:'syranna'});
  assert.equal(s.result().at,60);assert.equal(commits(s,'interview').length,0);
  assert(s.session.audit().some(e=>e.type==='interruption'&&e.adapterId==='interview'&&e.reason==='deadline'));
  assert.deepEqual(s.result().entryGrants,[]);assert.equal(key(s).position.at,'supply');
  assert.equal(outcome(s,'nodes'),0);assert.equal(outcome(s,'follow-up'),false);clean(s);
});

test('the example stops at a refused handoff, preserving the two completed nodes',()=>{
  const s=open({receiverAccepts:false});
  assert.deepEqual(playApproach(s.player),{stopped:'handoff',failed:[]});
  assert.equal(key(s).position.holder,'wizard');assert.equal(s.result().approachEvidence.crossings.length,0);
  assert.equal(outcome(s,'nodes'),1);assert.equal(outcome(s,'follow-up'),false);clean(s);
});
