// Native resource evidence, deliberately separate from the pure map fixtures.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const dir=pathToFileURL(process.argv[2]+'/');
const card=JSON.parse(readFileSync(new URL('gate.json',dir)));
const {openGate}=await import(new URL('gate_transport.mjs',dir));
const {Actor}=await import(new URL('../'+card.native+'/adventure/native.mjs',dir));
const cast=h=>h.view().attempts.find(d=>d.adapterId==='spell:Gate');
const quote=h=>h.quotes(cast(h))[0];
const counts=h=>h.result().actual.delivered.length;
const entries=r=>r.timeline.flatMap(b=>b.entries);
const small=opts=>openGate({demand:3,geometry:{lanes:1},...opts});
const open=h=>{h.execute(cast(h));return h.clock();};
assert.throws(()=>openGate({slots:[9]}),/foreign/);
const unprepared=small({prepare:false});assert.equal(unprepared.clock(),0);
assert.equal(unprepared.member.actor.prepared.has('Gate'),false);assert.equal(cast(unprepared),undefined);
const full=openGate(),actor=full.member.actor;
assert.ok(actor instanceof Actor);assert.equal(actor.p.cls,'Cleric');assert.equal(actor.p.level,17);
const before=actor.slots.slice(),base=full.result(),b=base.binding;
assert.equal(base.missionStart,28800);assert.equal(base.receipt.kind,'long-rest');assert.equal(base.receipt.recoveryEvidence.method,'Actor.rest');
assert.equal(base.receipt.at,full.clock());assert.equal(full.audit().filter(e=>e.type==='rest-recovery').length,1);
const initialPrepared=unprepared.member.access().ordinaryPrepared,prepared=full.member.access().ordinaryPrepared;
assert.ok(!initialPrepared.includes('Gate')&&prepared.includes('Gate')&&actor.prepared.has('Gate'));
assert.equal(initialPrepared.length,prepared.length);assert.equal(initialPrepared.filter(n=>!prepared.includes(n)).length,1);
assert.equal(b.basis,'class-list');assert.ok(b.families.includes('slot'));assert.equal(b.sourceRef.pointer,'/XPHB/Gate/class/0');
assert.ok(full.member.access().grants.some(g=>g.resource==='Gate'&&g.id===b.grantId));
const declaration=cast(full),ticket=quote(full);
assert.equal(ticket.cost.grantId,b.grantId);assert.equal(ticket.cost.slotRank,9);assert.equal(ticket.cost.route,'slot');
assert.equal(ticket.cost.ruleRef.name,'Spellcasting');assert.equal(ticket.cost.printRef.sha256,card.rules.Gate.ref.sha256);
assert.equal(ticket.channel,'main');assert.equal(ticket.duration,6);
assert.deepEqual(ticket.cost.cast.components,{verbal:true,somatic:true,materials:[{text:'a diamond worth 5,000+ GP',minCp:500000,consumed:false,focusOrPouchAllowed:false}]});
assert.deepEqual(full.view().observation.own.state.inventory.items,[{id:'mission-diamond',form:'diamond',valueCp:500000}]);
assert.equal(before[8],1);assert.equal(counts(full),0);
assert.throws(()=>full.quotes({...declaration,grantId:'invented'}));assert.deepEqual(actor.slots,before);
assert.throws(()=>full.quotes({...declaration,target:{...declaration.target,mode:'named'}}),/coverage gap/);
for(const changed of [{destination:declaration.target.origin},{front:'backs'},{diameter:30}])assert.throws(()=>full.quotes({...declaration,target:{...declaration.target,...changed}}));
const fake={claim:{spell:'Gate',route:'slot',rank:9,grantId:'invented'}};
assert.deepEqual(full.member.io.enumerate(fake,full.member.io.snapshot()),[]);
assert.throws(()=>unprepared.quotes(declaration),/no current casting path/);
for(const component of ['missing','cheap','on-ground']){
  const h=small({component});assert.ok(h.member.actor.prepared.has('Gate'));assert.equal(cast(h),undefined);
  assert.throws(()=>h.quotes(declaration),/no current casting path/);
  assert.equal(h.member.actor.slots[8],1);assert.equal(h.audit().filter(e=>e.type==='payment').length,0);
  const items=h.view().observation.own.state.inventory.items;
  if(component==='cheap')assert.equal(items[0].valueCp,499999);else assert.deepEqual(items,[]);
}

const t=open(full);
assert.equal(actor.con,'Gate');assert.deepEqual(actor.slots,[...before.slice(0,8),0]);assert.equal(full.member.actor,actor);
assert.deepEqual(full.result().timeline,[]);assert.equal(counts(full),0,'opening is not transport');
assert.equal(full.view().observation.visible.visibleExit,declaration.target.destination);
assert.equal(cast(full),undefined);assert.throws(()=>full.quotes(declaration),/no current casting path/);
const paid=full.audit().filter(e=>e.type==='payment');assert.equal(paid.length,1);assert.equal(paid[0].accepted,true);
assert.equal(paid[0].after.guide.state.slots[8],0);assert.equal(paid[0].before.guide.state.slots[8],1);
assert.deepEqual(paid[0].before.guide.state.inventory,paid[0].after.guide.state.inventory);
full.advanceTo(t+59);assert.equal(actor.con,'Gate');full.advanceTo(t+60);assert.equal(actor.con,'');
const r=full.result();assert.equal(r.windows.length,1);assert.equal(r.status,'duration ended');
assert.equal(r.windows[0].closedAt-t,60);assert.equal(r.rankEligible,false);
// Closed-form independent witness for THIS map only: two dense files, front at
// -1, 12 five-foot steps/turn, 128-cell exit deep enough for the leading pair.
const x0=i=>-1-Math.floor(i/2);
assert.equal(r.timeline.length,10);
for(const [j,batch] of r.timeline.entries()){
  assert.equal(batch.at,t+1+6*j);assert.equal(batch.round,j);assert.equal(batch.turns.length,1000);
  const ids=new Set();
  for(const turn of batch.turns){const i=Number(turn.id.slice(8))-1;ids.add(turn.id);
    assert.equal(turn.lane,i%2);assert.equal(turn.from,x0(i)+12*j);assert.equal(turn.to,x0(i)+12*(j+1));
    assert.equal(turn.action,'Dash');assert.equal(turn.actionLeft,0);assert.equal(turn.moved,60);
  }
  assert.equal(ids.size,1000);assert.equal(batch.entries.length,24);
}
const expected=r.positions.filter((p,i)=>x0(i)+120>=1).map(p=>p.id);
assert.equal(r.actual.total,1000);assert.deepEqual(r.actual.delivered,expected);assert.equal(expected.length,238);
assert.equal(new Set(r.positions.map(p=>p.lane+':'+p.x)).size,1000);
const arrived=entries(r).map(e=>e.id),onLanding=r.positions.filter(p=>p.x===0).map(p=>p.id);
assert.equal(arrived.length,240);assert.equal(onLanding.length,2);
full.advanceTo(t+61);const intake=full.result();assert.equal(intake.timeline.at(-1).castId,null);
assert.deepEqual(intake.timeline.at(-1).intakes,onLanding.map(id=>({id,accepted:true})));
assert.deepEqual(intake.actual.delivered,arrived);assert.deepEqual(entries(intake),entries(r));
assert.equal(intake.deadlineAt-intake.missionStart,86400);full.advanceTo(intake.deadlineAt);
const final=full.result();assert.deepEqual(entries(final),entries(r));assert.deepEqual(final.actual.delivered,arrived);
assert.deepEqual(full.view().attempts,[]);assert.throws(()=>full.advanceTo(final.deadlineAt+1));

// Private adjudication cannot change even the quoted version or cost. Do not
// pass the edition, result(), or the hidden scenario flags to decision code.
const variants=[{}, {destination:'ruler-refuses'}, {capacity:0}, {capacity:1}, {destination:'unmapped-exit'}].map(o=>small(o));
const observation=variants[0].view(),q=quote(variants[0]);
for(const h of variants){assert.deepEqual(h.view(),observation);assert.deepEqual(quote(h),q);open(h);
  assert.equal(h.member.actor.slots[8],0);assert.equal(h.result().timeline.length,0);}
const [clear,ruler,refusing,limited,unknown]=variants;
assert.equal(ruler.result().status,'prevented by ruler');assert.equal(ruler.member.actor.con,'');
assert.equal(unknown.result().actual,null);assert.equal(unknown.member.actor.con,'Gate');
assert.deepEqual(clear.view(),refusing.view());assert.deepEqual(clear.view(),limited.view());
for(const h of variants)h.advanceTo(h.clock()+72);
assert.equal(counts(clear),3);assert.equal(counts(ruler),0);assert.equal(entries(ruler.result()).length,0);
assert.equal(unknown.result().actual,null);assert.ok(unknown.result().gaps.length);assert.equal(unknown.member.actor.con,'');
assert.equal(counts(refusing),0);assert.deepEqual(refusing.result().positions.map(p=>p.x),[0,-1,-2]);
assert.equal(entries(refusing.result()).length,1);assert.ok(refusing.result().timeline[0].intakes.some(e=>!e.accepted));
assert.equal(counts(limited),1);assert.equal(limited.result().positions[1].x,0);

const drill=small({reverseRounds:[1]});const start=open(drill);drill.advanceTo(start+1);
assert.deepEqual(drill.result().actual.delivered,['evacuee-1','evacuee-2','evacuee-3']);
drill.advanceTo(start+7);assert.equal(counts(drill),0);assert.deepEqual(drill.result().positions.map(p=>p.x),[-1,-2,-3]);
assert.deepEqual(drill.result().timeline[1].entries.map(e=>e.direction),[-1,-1,-1]);
drill.advanceTo(start+13);assert.deepEqual(drill.result().actual.delivered,['evacuee-1','evacuee-2','evacuee-3']);
assert.equal(drill.result().timeline.flatMap(t=>t.intakes).length,6); // only three currently received

const partial=openGate({demand:80,geometry:{lanes:1,setback:2},dash:false});const p=open(partial);
partial.advanceTo(p+1);assert.equal(counts(partial),3);assert.equal(partial.result().timeline[0].entries.length,4);
partial.advanceTo(p+7);assert.equal(counts(partial),9);assert.equal(partial.member.actor.con,'Gate');
partial.execute(partial.view().attempts.find(d=>d.adapterId==='release-Gate'));
assert.equal(partial.clock(),p+7,'voluntarily ending concentration needs no action/time');assert.equal(partial.member.actor.con,'');
const stopped=partial.result();assert.equal(stopped.status,'voluntary end');assert.equal(stopped.timeline.length,2);
partial.advanceTo(p+13);assert.equal(counts(partial),10);partial.advanceTo(p+65);
assert.deepEqual(entries(partial.result()),entries(stopped));assert.equal(counts(partial),10);
assert.equal(partial.result().windows[0].closedAt,p+7);assert.equal(partial.member.actor.slots[8],0);

// The grid belongs to the mission. Queuers may walk BEFORE an off-grid cast;
// a completed cast doesn't issue new actions between the existing ticks.
const late=small({geometry:{lanes:1,setback:3},dash:false});const deployment=late.clock();
late.advanceTo(deployment+8);assert.deepEqual(late.result().positions.map(p=>p.x),[-1,-2,-3]);
assert.equal(entries(late.result()).length,0);assert.equal(open(late),deployment+14);
late.advanceTo(deployment+18);assert.equal(entries(late.result()).length,0);
late.advanceTo(deployment+19);late.advanceTo(deployment+19);
assert.deepEqual(late.result().timeline.map(b=>b.at-deployment),[7,13,19]);assert.equal(counts(late),3);

// Same original Actor, actual Session world events. Seed changes the native
// save, never the public prefix, quote or source identity. 20 damage, DC 10.
const hazards=[1,2,1].map(damageSeed=>small({demand:20,damageSeed}));
const [failed,saved,inert]=hazards;const hp=failed.member.actor.hp;
const damageAt=failed.clock()+10; // strictly between passenger turns
for(const h of [failed,saved])h.scheduleDamage(damageAt,20);
inert.scheduleIncapacitation(damageAt+3); // tied with second file turn; condition goes first
const v=failed.view(),payment=quote(failed),source=failed.result().sourceSnapshot;
for(const h of hazards){assert.deepEqual(h.view(),v);assert.deepEqual(quote(h),payment);assert.equal(h.result().sourceSnapshot,source);
  open(h);h.advanceTo(damageAt-1);assert.equal(h.member.actor.con,'Gate');assert.equal(counts(h),11);}
for(const [h,con] of [[failed,''],[saved,'Gate']]){
  h.advanceTo(damageAt);assert.equal(h.member.actor.con,con);assert.equal(h.member.actor.hp,hp-20);assert.ok(h.member.actor.hp>0);
  const events=h.audit().filter(e=>e.type==='world'&&e.adapterId==='guide-damage');assert.equal(events.length,1);
  const [hit]=events;assert.equal(hit.at,damageAt);assert.equal(hit.declaration.amount,20);assert.equal(hit.before.guide.state.hp,hp);
  assert.equal(hit.before.guide.state.con,'Gate');assert.equal(hit.after.guide.state.hp,hp-20);assert.equal(hit.after.guide.state.con,con);
}
assert.equal(failed.result().windows[0].closedAt,damageAt);assert.equal(saved.result().windows.length,0);
inert.advanceTo(damageAt+3);assert.equal(inert.member.actor.hp,hp);assert.equal(inert.member.actor.incapacitated,true);assert.equal(inert.member.actor.con,'');
assert.equal(inert.result().windows[0].closedAt,damageAt+3);assert.deepEqual(inert.view().attempts,[]);
const loss=inert.audit().find(e=>e.type==='world'&&e.adapterId==='guide-incapacitated');
assert.ok(loss&&!loss.before.guide.state.incapacitated&&loss.after.guide.state.incapacitated);assert.equal(loss.after.guide.state.con,'');
for(const h of hazards)h.advanceTo(damageAt+9);
for(const h of [failed,inert]){assert.equal(entries(h.result()).length,12);assert.equal(counts(h),12);assert.equal(h.member.actor.slots[8],0);}
assert.equal(entries(saved.result()).length,20);assert.equal(counts(saved),20);
console.log(`Gate: ${r.actual.total} demanded, ${arrived.length} crossed / ${expected.length} received at expiry, ${final.actual.delivered.length} received at deadline. Early release: 10 crossed / 9 then 10 received. Native damage save, loss and positive-HP incapacitation verified.`);
