// Only the casting transaction; no test adapter deals damage or grants a secondary effect.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {AdventureSession} from '../strength/adventure/session.mjs';
const [dir,...picks]=process.argv.slice(2);
const load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const {openParty}=await load('party_source');
const {Actor,Dice}=await load('native');
const {createInformationState,createInformationResolver}=await load('information');
let revision=0,voice=true,hand=true,matter=true,tool=null,session;
const inventory={read:()=>({revision,voice,hand,matter}),artificerFocus:()=>tool,
  allows:(_spell,c)=>(!c.verbal||voice)&&(!c.somatic||hand)&&(!c.materials.length||matter)};
const clock=()=>session?.now??0;
const party=openParty({members:picks.map((pick,i)=>({pick,id:`p${i}`,inventory,lastLongRestFinished:null})),clock,
  dice:new Dice(451),createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:clock}})});
const [wizard,cleric,warlock,artificer,fixed]=party.actors;
const claim=(a,n,basis='class-cantrip')=>{
  const row=a.sourceInventory.find(r=>r.resource===n && r.basis===basis);
  assert.ok(row?.grantId,`no ${a.identity} ${basis} ${n}`);
  return {grantId:row.grantId,spell:n,route:'cantrip',rank:0};
};
const quotes=(a,c)=>a.io.enumerate({actorId:a.id,claim:c},a.io.snapshot());
const ticket=(a,c)=>{
  const before=a.io.snapshot(),qs=quotes(a,c);assert.deepEqual(before,a.io.snapshot());
  assert.equal(qs.length,1,`${a.identity}: ${c.spell}`);return {...qs[0],expectedVersion:before.version};
};
const deny=(a,c)=>assert.deepEqual(quotes(a,c),[]);
const pay=(a,c,t)=>a.io.commit({actorId:a.id,claim:c},t);
for(const a of party.actors)assert(a.actor instanceof Actor);
assert.equal(wizard.access().ordinaryPrepared.length,14);
assert.equal(wizard.access().alwaysPrepared.length,5);
assert(wizard.access().longBook.includes('Passwall') && wizard.actor.prepared.has('Passwall'));
assert(!wizard.access().longBook.includes('Fire Bolt') && !wizard.access().prepared.includes('Fire Bolt'));
assert(!cleric.actor.p.taskPermissions.guidance); // explicitly rebuilt, not legacy permission
assert(warlock.actor.p.taskPermissions.guidance && artificer.actor.p.taskPermissions.mending);
assert(!fixed.sourceInventory.some(r=>r.families?.includes('cantrip')));

const fire=claim(wizard,'Fire Bolt'), message=claim(artificer,'Message');
const initial=wizard.actor.slots.slice(), old=ticket(wizard,fire);
assert.equal(old.cost.rank,0);assert.equal(old.cost.slotRank,null);assert.equal(old.cost.duration,6);
assert.equal(old.cost.channel,'main');assert.equal(old.cost.ruleRef.name,'Spellcasting');
assert.deepEqual(old.cost.cast.components,{verbal:true,somatic:true,materials:[]});
assert.deepEqual(wizard.actor.can('Fire Bolt',0,{adventureFamily:'cantrip'}),['cantrip',0]);
deny(wizard,{...fire,rank:1});deny(wizard,{...fire,route:'slot'});deny(wizard,claim(wizard,'Mage Hand','elective'));
deny(wizard,{...fire,spell:'Mage Hand'});deny(wizard,{...fire,grantId:'invented'});deny(fixed,fire);deny(cleric,fire);
assert(!pay(fixed,fire,old));assert(!pay(wizard,fire,{...old,cost:{...old.cost,rank:1}}));
voice=false;revision++;deny(wizard,fire);voice=true;hand=false;revision++;deny(wizard,fire);hand=true;revision++;
assert(!pay(wizard,fire,old));assert.deepEqual(wizard.actor.slots,initial);

const light=claim(cleric,'Light'), blast=claim(warlock,'Eldritch Blast');
assert.equal(ticket(warlock,blast).cost.ruleRef.name,'Pact Magic');
assert.deepEqual(ticket(cleric,light).cost.cast.components,{verbal:true,somatic:false,
  materials:[{text:'a firefly or phosphorescent moss',minCp:0,consumed:false,focusOrPouchAllowed:true}]});
matter=false;revision++;deny(cleric,light);matter=true;revision++;
for(tool of [null,{held:false,uid:"Thieves' Tools|XPHB"},{held:true,uid:"Smith's Tools|XPHB",proficient:false}]){
  revision++;deny(artificer,message);
}
tool={held:true,uid:"Tinker's Tools|XPHB"};revision++;
const art=ticket(artificer,message);
assert.deepEqual(art.cost.cast.components.materials.map(m=>m.text),['a copper wire','Artificer spellcasting tool in hand']);
assert(!art.cost.cast.components.verbal && art.cost.cast.components.somatic);
for(const [a,c] of [[cleric,light],[warlock,blast],[artificer,message]]){
  const t=ticket(a,c),slots=a.actor.slots.slice();assert(pay(a,c,t));assert(!pay(a,c,t));
  assert.deepEqual(a.actor.slots,slots);assert(!a.actor.slotTurn);
}

// No token for a free action. Use the real Session clock, precheck and payment
// seam. A new ticket at the new revision still can't buy a second main action.
const row=wizard.sourceInventory.find(r=>r.grantId===fire.grantId);
session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,
  actors:[{id:wizard.id,identity:wizard.identity,zone:'room',io:wizard.io}],zones:[{id:'room',sourceRef:'test:room'}],
  adapters:[{id:'cast',sourceRef:row.ruleRef.sourceId,testRefs:['tests/adventure_cantrip_choices.mjs'],edition:party.edition,
    precheck:wizard.io.plan,begin:()=>({ok:true}),resolve:()=>({ok:true})}],geometry:{sense:()=>[]},knowledgeView:()=>[]});
const next=()=>session.quotes(wizard.id,{adapterId:'cast',...fire})[0];
const first=next(), stale=next(), nativeTicket=ticket(wizard,fire), before=wizard.io.snapshot();
session.start(first);assert.throws(()=>session.start(stale),/stale/);assert.throws(()=>session.start(next()),/occupied/);
assert.deepEqual(wizard.io.snapshot().state,before.state);assert.notEqual(wizard.io.snapshot().version,before.version);
assert(!pay(wizard,fire,nativeTicket));assert.equal(session.nextEvent(),6);
assert.equal(session.audit().filter(e=>e.type==='payment' && e.accepted).length,1);
assert.equal(session.audit().at(-1).type,'completion');session.start(next());assert.equal(session.nextEvent(),12);
assert.equal(session.audit().filter(e=>e.type==='payment' && e.accepted).length,2);
assert.deepEqual(wizard.actor.slots,initial);

// A real rest cannot change the initial selections or spend a preparation on
// an elective rank-zero spell, even on a daily caster.
const kept=cleric.access().grants.filter(g=>g.acquisition==='acquired' && g.resource==='Light');
party.rests.begin(cleric.id,'long');session.advanceTo(clock()+8*3600);
const {event}=party.rests.apply(party.rests.finish(cleric.id).recovery);
const ordinary=cleric.access().ordinaryPrepared;
assert.throws(()=>cleric.prepare(event,['Guidance',...ordinary.slice(1)]));
assert.deepEqual(cleric.access().grants.filter(g=>g.acquisition==='acquired' && g.resource==='Light'),kept);
ticket(cleric,light);deny(cleric,claim(cleric,'Guidance','elective'));
