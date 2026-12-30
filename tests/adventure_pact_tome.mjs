// Real source selections, RestAuthority, Actor/IO and one shared inventory.
// Spell effects remain outside this transaction/lifecycle regression.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {AdventureSession} from '../strength/adventure/session.mjs';
const [dir,mode]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const {openParty}=await load('party_source'),{Dice}=await load('native');
const {createInformationState,createInformationResolver}=await load('information');
const {createCastingInventory}=await load('casting_inventory');
const packet=JSON.parse(readFileSync(dir+'/packet.json'));
const SOURCE='authored:tome-quiet-inventory-and-transaction-test';
const chosen={cantrips:['Guidance|XPHB','Light|XPHB','Mending|XPHB'],rituals:['Find Familiar|XPHB','Detect Magic|XPHB']};
const ff=packet.index.spells.find(s=>s.ref.name==='Find Familiar');
const family=(m,spell,route,basis='pact-tome')=>m.sourceInventory.find(g=>g.resource===spell&&g.basis===basis&&g.families.includes(route));
function trial(level,{incense=2,incenseValue=1000,pouch=false,willing=true}={}){
  let session;const clock=()=>session?.now??0,locate=id=>session?.position(id)?.at??'camp';
  const ids=['owner','other'],inventory=createCastingInventory({clock,locate,
    accepts:()=>willing, // explicit hand-to-hand test participants, not a general NPC rule
    withinReach:({actorId,recipientId,at})=>locate(actorId)===(recipientId?locate(recipientId):at),
    actors:ids.map(id=>({id,hands:2,canSpeak:true,wearingArmor:true,sourceRef:SOURCE})),
    items:[...ids.flatMap(id=>[{id:'baton-'+id,kind:'plain',holder:id,sourceRef:SOURCE},{id:'plain-book-'+id,kind:'plain',holder:id,sourceRef:SOURCE}]),
      ...(incense?[{id:'incense',kind:'material',holder:'owner',quantity:incense,valueCp:incenseValue,componentText:ff.components.m.text,sourceRef:ff.ref.sourceId}]:[]),
      ...(pouch?[{id:'pouch',kind:'component-pouch',holder:'owner',sourceRef:SOURCE}]:[])]});
  const party=openParty({members:ids.map(id=>({id,pick:`Warlock:${level}:0:0:0:0`,zone:'camp',lastLongRestFinished:null,inventory:inventory.forActor(id)})),
    clock,dice:new Dice(1),createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:clock}})});
  const actor=id=>party.actors.find(m=>m.id===id);
  const transfer={id:'move-person',sourceRef:SOURCE,edition:party.edition,testRefs:['tests/adventure_pact_tome.mjs'],
    propose:()=>[],precheck:()=>({channel:'movement',duration:6,payment:null}),begin:()=>({ok:true}),
    resolve:ctx=>({ok:true,effects:[{kind:'transfer',mode:'teleport',ids:[ctx.actorId],from:session.position(ctx.actorId).at,to:ctx.attempt.to,
      capacity:1,loads:[{id:ctx.actorId,units:1}]}]})};
  const casting={id:'payment-window',sourceRef:SOURCE,edition:party.edition,testRefs:['tests/adventure_pact_tome.mjs'],
    propose:()=>[],precheck(o,d){const m=actor(o.actorId),q=m.io.enumerate({actorId:m.id,claim:d.claim},m.io.snapshot())[0];assert.ok(q);
      return {channel:q.cost.channel,duration:q.cost.duration,payment:{timing:'start',claim:d.claim}};},begin:()=>({ok:true}),
    resolve:ctx=>({ok:ctx.paid,information:[{sourceRef:SOURCE,scope:'Actual payment and occupied interval only; spell effect/concentration/creature remains unimplemented.'}]})};
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,identity:m.identity,zone:'camp',io:m.io})),
    zones:['camp','far'].map(id=>({id,sourceRef:SOURCE})),sourceSnapshot:party.sourceSnapshot,
    // Each local participant/item is explicitly within 5 ft in this quiet
    // setup. The source-qualified full Utilize interval is not a universal
    // extra tax on every legal free object interaction in other scenes.
    geometry:{sense:({actorId})=>({at:locate(actorId)})},knowledgeView:()=>[],
    adapters:[transfer,casting,...inventory.adapters({edition:party.edition,sourceRef:SOURCE,testRefs:['tests/adventure_pact_tome.mjs'],
      timing:()=>({channel:'main',duration:6})})]});
  inventory.bindSession(session);
  function doAction(id,adapterId,fields={}){const [q]=session.quotes(id,{adapterId,...fields});assert.ok(q);const action=session.start(q);session.advanceTo(q.at+q.duration);return action;}
  function rest(id='owner',kind='short'){
    party.rests.begin(id,kind);session.advanceTo(party.rests.nextBoundary(id));
    const applied=party.rests.apply(party.rests.finish(id).recovery);assert.equal(applied.status,'applied');return applied.event;
  }
  function quotes(spell,route='cantrip',id='owner',basis='pact-tome'){
    const m=actor(id),g=family(m,spell,route,basis);assert.ok(g,spell+' source grant');
    const claim={spell,route,grantId:g.grantId};return {m,g,claim,rows:m.io.enumerate({actorId:id,claim},m.io.snapshot())};
  }
  function cast(spell,route='cantrip',id='owner'){
    const {claim,rows}=quotes(spell,route,id);assert.ok(rows.length,'legal actual source payment: '+spell);
    return {action:doAction(id,'payment-window',{claim}),cost:rows[0].cost};
  }
  return {party,session,inventory,actor,rest,quotes,cast,doAction};
}
function assertClean(t){assert.deepEqual(t.session.assessment().executionFaults,[]);}
function book(t,id='owner'){return t.actor(id).tome.view().book;}
function conjure(t,id='owner',kind='short',choices=chosen){const event=t.rest(id,kind);const receipt=t.actor(id).tome.conjure(event,choices);return {event,receipt};}

if(mode==='partial'){
  const t=trial(2),m=t.actor('owner');assert.equal(m.tome.view().invocations.unresolvedPositions,2);
  assert.equal(m.tome.view().invocations.known.length,1);const e=t.rest();
  assert.throws(()=>m.tome.conjure(e,chosen),/unresolved initial choices/);
  assert.equal(book(t),null);assert.equal(t.quotes('Find Familiar','slot').rows.length,0);assertClean(t);
  console.log('L2 original unresolved invocation positions remain a gap, not empty slots or invented choices.');process.exit(0);
}
for(const level of [1,2]){
  const t=trial(level),m=t.actor('owner'),a=m.actor,io=m.io;
  const original={known:[...a.p.known].sort(),fixed:m.access().fixedPrepared,ordinary:m.access().ordinaryPrepared,
    capacity:m.access().prepCapacity,taskPermissions:structuredClone(a.p.taskPermissions),grants:m.access().grants.filter(g=>!g.id.includes('pact-tome'))};
  assert.equal(m.tomeEvidence.invocations.capacity,level===1?1:3);assert.equal(m.tomeEvidence.invocations.unresolvedPositions,0);
  assert.equal(m.tomeEvidence.selection.exactPick,`Warlock:${level}:0:0:0:0`);
  assert.deepEqual(m.tomeEvidence.historicalBookIntent.cantrips,['Guidance|XPHB']);assert.equal(m.tomeEvidence.historicalBookIntent.unresolvedCantripPositions,2);
  assert.equal(book(t),null);assert.equal(t.quotes('Guidance').rows.length,0);
  const before=m.io.snapshot();assert.throws(()=>m.tome.conjure({id:'fake',actorId:'owner',kind:'short-rest',completed:true,at:0,origin:'physical-period'},chosen),/actually completed/);
  assert.deepEqual(m.io.snapshot(),before);assert.equal(book(t),null);
  const event=t.rest();assert.equal(event.recoveryEvidence.method,'Actor.rest');assert.equal(event.at,3600);
  assert.throws(()=>m.tome.conjure({...event},chosen),/actually completed/);
  assert.throws(()=>m.tome.conjure(event,{...chosen,cantrips:['Eldritch Blast|XPHB','Light|XPHB','Mending|XPHB']}),/already prepares/);
  assert.throws(()=>m.tome.conjure(event,{...chosen,cantrips:['Guidance|XPHB','Guidance|XPHB','Light|XPHB']}),/duplicate/);
  assert.throws(()=>m.tome.conjure(event,{...chosen,rituals:['Hex|XPHB','Detect Magic|XPHB']}),/unsupported|wrong Tome/);
  assert.equal(book(t),null,'invalid selections neither consume the rest nor create a book');
  const receipt=m.tome.conjure(event,chosen),first=receipt.bookId;
  assert.equal(t.inventory.inspect(first).holder,'owner');assert.equal(t.inventory.inspect(first).held,true);
  assert.throws(()=>m.tome.conjure(event,chosen),/actually completed/);
  assert.equal(book(t).id,first);assert.equal(m.actor,a);assert.equal(m.io,io);
  assert.deepEqual(m.access().ordinaryPrepared,original.ordinary);assert.equal(m.access().prepCapacity,original.capacity);
  assert.deepEqual([...a.p.known].sort(),original.known);assert.deepEqual(a.p.taskPermissions,original.taskPermissions);
  assert.deepEqual(m.access().grants.filter(g=>!g.id.includes('pact-tome')),original.grants,'book lane does not retire other paid/granted positions');
  assert.ok(original.fixed.every(n=>m.access().prepared.includes(n)));
  const snapshot=m.io.snapshot(),q=t.quotes('Light').rows[0];assert.ok(q);assert.equal(q.cost.route,'cantrip');assert.equal(q.cost.bookReceipt.id,first);
  for(let i=0;i<3;i++)t.quotes('Light');assert.deepEqual(m.io.snapshot(),snapshot,'quotation is read-only');
  t.doAction('owner','inventory:give',{itemId:first,to:'other'});
  assert.equal(t.inventory.inspect(first).holder,'other');assert.equal(book(t).onPerson,false);
  assert.equal(t.quotes('Light').rows.length,0);assert.equal(t.quotes('Detect Magic','slot').rows.length,0);
  assert.equal(m.io.commit({actorId:'owner',claim:t.quotes('Light').claim},{...q,expectedVersion:snapshot.version,actionId:'old-book',phase:'start'}),false);
  assert.deepEqual(m.access().fixedPrepared,original.fixed);
  assert.equal(t.quotes('Light','cantrip','other').rows.length,0,'taking someone else\'s book grants no spell');
  assert.equal(t.quotes('Minor Illusion','cantrip','other','class-cantrip').rows.length,0,'someone else\'s book is not a generic focus');
  t.doAction('other','inventory:drop',{itemId:first});t.doAction('owner','inventory:take',{itemId:first});
  assert.equal(book(t).onPerson,true);assert.ok(t.quotes('Light').rows.length);
  t.doAction('owner','inventory:stow',{itemId:first});assert.ok(m.access().prepared.includes('Light'));
  assert.equal(t.quotes('Light').rows.length,0,'on-person preparation does not mean an in-hand focus');assert.ok(t.quotes('Guidance').rows.length);
  t.doAction('owner','inventory:hold',{itemId:first});t.doAction('owner','inventory:hold',{itemId:'baton-owner'});
  assert.equal(m.io.snapshot().state.inventory.freeHand,false);assert.ok(t.quotes('Light').rows.length,'held focus supplies its actual M hand');
  assert.equal(t.quotes('Guidance').rows.length,0,'S-only spell still needs an available hand');
  t.doAction('owner','inventory:stow',{itemId:'baton-owner'});
  // Same spell choices can be retained because the previous book disappears;
  // independent prepared sources remain excluded from the new choice set.
  const replaceEvent=t.rest(),oldQuote=t.quotes('Light').rows[0],oldSnapshot=m.io.snapshot();
  assert.throws(()=>m.tome.conjure(replaceEvent,{...chosen,cantrips:['Eldritch Blast|XPHB','Light|XPHB','Mending|XPHB']}),/already prepares/);
  assert.equal(book(t).id,first);assert.equal(t.inventory.inspect(first).alive,true);assert.deepEqual(m.io.snapshot(),oldSnapshot);
  const second=m.tome.conjure(replaceEvent,chosen).bookId;assert.notEqual(second,first);
  assert.equal(t.inventory.inspect(first).alive,false);assert.equal(t.inventory.inspect(first).endReason,'replaced');
  assert.equal(m.io.commit({actorId:'owner',claim:t.quotes('Light').claim},{...oldQuote,expectedVersion:oldSnapshot.version,actionId:'stale-generation',phase:'start'}),false);
  t.doAction('owner','inventory:give',{itemId:second,to:'other'});
  const third=conjure(t).receipt.bookId;assert.equal(t.inventory.inspect(second).alive,false,'replacement removes the old book even from another holder');
  assert.equal(t.inventory.inspect(second).holder,null);assert.notEqual(third,second);
  const alternate={cantrips:['Fire Bolt|XPHB','Light|XPHB','Mending|XPHB'],rituals:['Alarm|XPHB','Detect Magic|XPHB']};
  conjure(t,'owner','short',alternate);assert.equal(t.inventory.inspect(third).alive,false);
  assert.equal(t.quotes('Guidance').rows.length,0);assert.equal(t.quotes('Find Familiar','slot').rows.length,0);
  assert.ok(t.quotes('Fire Bolt').rows.length);assert.ok(t.quotes('Alarm','ritual').rows.length);
  assert.deepEqual([...a.p.known].sort(),original.known);assert.ok(original.fixed.every(n=>m.access().prepared.includes(n)));
  assert.equal(m.actor,a);assert.equal(m.io,io);assertClean(t);
}
{
  const t=trial(1,{incense:0});conjure(t);assert.equal(t.quotes('Find Familiar','slot').rows.length,0);
  assert.equal(t.quotes('Find Familiar','ritual').rows.length,0,'held Tome does not waive costly consumed M');assertClean(t);
}
{
  const t=trial(1,{incenseValue:999});conjure(t);assert.equal(t.quotes('Find Familiar','slot').rows.length,0);
  assert.equal(t.inventory.inspect('incense').quantity,2,'an insufficient-value bundle is not consumed');
}
{
  const t=trial(1,{pouch:true});conjure(t);const id=book(t).id;t.doAction('owner','inventory:stow',{itemId:id});
  assert.ok(t.quotes('Light').rows.length,'an actual component pouch supports ordinary noncostly M');
  t.doAction('owner','inventory:give',{itemId:'pouch',to:'other'});assert.equal(t.quotes('Light').rows.length,0);
  t.doAction('owner','inventory:hold',{itemId:'plain-book-owner'});assert.equal(t.quotes('Light').rows.length,0,'an ordinary book is not a focus');
  assertClean(t);
}
{
  const t=trial(2),m=t.actor('owner');conjure(t);const {rows,claim}=t.quotes('Find Familiar','slot'),before=m.io.snapshot();
  t.doAction('owner','inventory:give',{itemId:'incense',to:'other'});
  assert.equal(m.io.commit({actorId:m.id,claim},{...rows[0],expectedVersion:before.version,actionId:'lost-material',phase:'start'}),false);
  assert.deepEqual(m.actor.slots,before.state.slots);assert.equal(t.inventory.inspect('incense').quantity,2);
  assert.equal(t.quotes('Find Familiar','ritual').rows.length,0);assertClean(t);
}
for(const route of ['slot','ritual']){
  const t=trial(2),m=t.actor('owner');conjure(t);const before=m.actor.slots.slice(),quantity=t.inventory.inspect('incense').quantity;
  const preview=t.quotes('Find Familiar',route);assert.equal(preview.rows[0].cost.duration,route==='slot'?3600:4200);
  assert.equal(preview.rows[0].cost.cast.components.materials[0].minCp,1000);assert.equal(preview.rows[0].cost.cast.components.materials[0].consumed,true);
  const cast=t.cast('Find Familiar',route);assert.equal(m.actor.slots[0],before[0]-Number(route==='slot'));
  assert.equal(t.inventory.inspect('incense').quantity,quantity-1);assert.equal(m.actor.summon,0);assert.deepEqual(m.actor.bodies,[]);
  assert.ok(t.session.audit().find(e=>e.actionId===cast.action&&e.type==='completion').payment.paid);
  assertClean(t);
}
{
  const t=trial(1),m=t.actor('owner');conjure(t);const slots=m.actor.slots.slice();
  const cast=t.cast('Light');assert.equal(cast.cost.route,'cantrip');assert.deepEqual(m.actor.slots,slots);
  const normal=t.cast('Detect Magic','slot');assert.equal(normal.cost.ruleRef.name,'Pact of the Tome');assert.equal(m.actor.slots[0],slots[0]-1);
  assert.ok(m.actor.p.mastery.has('Detect Magic'),'the historical native marker is retained, not used as a free grant');
  const g=family(m,'Detect Magic','slot');assert.deepEqual(m.io.enumerate({actorId:m.id,claim:{spell:'Detect Magic',grantId:g.grantId,route:'mastery'}},m.io.snapshot()),[]);
  assertClean(t);
}
{
  const t=trial(1),m=t.actor('owner'),a=m.actor;conjure(t);const first=book(t).id;
  a.hit(a.hp,new Dice(2));assert.equal(a.hp,0);assert.equal(a.dead,false);assert.equal(t.inventory.inspect(first).alive,true,'zero HP is not death');
  assert.equal(t.quotes('Guidance').rows.length,0,'prepared does not allow an unconscious caster to act');assertClean(t);
}
{
  const t=trial(1),m=t.actor('owner'),a=m.actor;conjure(t);const first=book(t).id;
  a.hit(a.hp+a.p.hp,new Dice(3)); // actual native massive-damage death
  assert.equal(a.dead,true);assert.equal(t.inventory.inspect(first).alive,false);assert.equal(book(t),null);
  assert.equal(t.inventory.inspect(first).endReason,'creator-death');
  // Lifecycle counterexample only: resurrection spell effects are not implemented.
  a.dead=false;a.hp=1;assert.equal(book(t),null);assert.equal(t.quotes('Guidance').rows.length,0);
  const restored=conjure(t,'owner','long');assert.notEqual(restored.receipt.bookId,first);assert.equal(m.actor,a);assert.equal(t.inventory.inspect(first).alive,false);
  assertClean(t);
}
{
  const t=trial(1);conjure(t);const id=book(t).id;t.doAction('owner','inventory:give',{itemId:id,to:'other'});
  const receiver=t.actor('other').actor;receiver.hit(receiver.hp+receiver.p.hp,new Dice(3));
  assert.equal(t.inventory.inspect(id).alive,true,'the holder\'s death is not the creator\'s death');
  conjure(t);assert.equal(t.inventory.inspect(id).alive,false);assertClean(t);
}
{
  const t=trial(1),m=t.actor('owner');const event=t.rest();t.session.advanceTo(t.session.now+1);
  assert.throws(()=>m.tome.conjure(event,chosen),/actually completed/);assert.equal(book(t),null);
}
{
  const t=trial(1),m=t.actor('owner');t.party.rests.begin('owner','short');t.session.advanceTo(3599);
  assert.equal(t.party.rests.finish('owner').status,'unfinished');
  assert.throws(()=>m.tome.conjure({id:'unfinished',actorId:'owner',kind:'short-rest',at:3599,completed:true,origin:'physical-period'},chosen),/actually completed/);
  t.party.rests.interrupt('owner',{kind:'damage',damage:1,sourceRef:SOURCE});assert.equal(book(t),null);
}
{
  const t=trial(1),m=t.actor('owner');t.party.rests.begin('owner','long');t.session.advanceTo(3600);
  const recovery=t.party.rests.interrupt('owner',{kind:'initiative',sourceRef:SOURCE});assert.ok(recovery);
  const applied=t.party.rests.apply(recovery);assert.equal(applied.event.kind,'short-rest');
  assert.throws(()=>m.tome.conjure(applied.event,chosen),/actually completed/,'interrupted-long-rest benefits are not silently treated as a completed Tome rest');
  assert.equal(book(t),null);
}
{
  const t=trial(1),a=t.actor('owner'),other=t.actor('other');const event=t.rest('other');
  assert.throws(()=>a.tome.conjure(event,chosen),/actually completed/);other.tome.conjure(event,chosen);assert.ok(book(t,'other'));assert.equal(book(t),null);
  t.doAction('owner','move-person',{to:'far'});
  const current=book(t,'other').id;
  assert.throws(()=>t.doAction('other','inventory:give',{itemId:current,to:'owner'}),/physical item/);assert.equal(t.inventory.inspect(current).holder,'other');
}
{
  const fake={read:()=>({revision:0,canSpeak:true,freeHand:true,book:true,held:[{id:'old-json-book',kind:'book-of-shadows'}]}),allows:()=>true};
  const party=openParty({members:[{id:'fake',pick:'Warlock:1:0:0:0:0',inventory:fake,lastLongRestFinished:null}],clock:()=>0,dice:new Dice(1),
    createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:()=>0}})});
  const [m]=party.actors;assert.equal(m.tome,null);const g=family(m,'Find Familiar','slot');
  assert.deepEqual(m.io.enumerate({actorId:m.id,claim:{spell:'Find Familiar',grantId:g.grantId,route:'slot',book:true,prepared:true}},m.io.snapshot()),[]);
  assert.ok([...party.gaps].some(g=>g.includes('custody/material authority is unbound')));
  assert.throws(()=>createCastingInventory({clock:()=>0,locate:()=> 'camp',withinReach:()=>true,accepts:()=>true,actors:[{id:'fake',hands:2,canSpeak:true,sourceRef:SOURCE}],
    items:[{id:'forged',kind:'book-of-shadows',holder:'fake',sourceRef:SOURCE}]}),/initial physical item/);
}
for(const condition of ['refuses','incapacitated','zero-hp','dead']){
  const t=trial(1,{willing:condition!=='refuses'});conjure(t);const id=book(t).id,a=t.actor('other').actor;
  if(condition==='incapacitated')a.incapacitated=true;
  if(condition==='zero-hp')a.hit(a.hp,new Dice(4));
  if(condition==='dead')a.hit(a.hp+a.p.hp,new Dice(4));
  assert.throws(()=>t.doAction('owner','inventory:give',{itemId:id,to:'other'}),/physical item/);
  assert.equal(t.inventory.inspect(id).holder,'owner');assertClean(t);
}
for(const duplicate of ['material','future-book']){
  let s;const clock=()=>s?.now??0;
  const inventory=createCastingInventory({clock,locate:()=> 'camp',withinReach:()=>true,accepts:()=>true,
    actors:[{id:'owner',hands:2,canSpeak:true,sourceRef:SOURCE}],items:[{id:'same-item',kind:'plain',holder:'owner',sourceRef:SOURCE}]});
  const party=openParty({members:[{id:'owner',pick:'Warlock:1:0:0:0:0',inventory:inventory.forActor('owner'),lastLongRestFinished:null}],clock,dice:new Dice(1),
    createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:clock}})});
  s=new AdventureSession({actors:party.actors.map(m=>({id:m.id,identity:m.identity,zone:'camp',io:m.io})),
    zones:[{id:'camp',sourceRef:SOURCE}],entities:[{id:duplicate==='material'?'same-item':'book-of-shadows:owner:1',kind:'item',zone:'camp'}],
    adapters:[],sourceSnapshot:party.sourceSnapshot,geometry:{sense:()=>({})},knowledgeView:()=>[]});
  if(duplicate==='material')assert.throws(()=>inventory.bindSession(s),/duplicate custody authority/);
  else{
    inventory.bindSession(s);party.rests.begin('owner','short');s.advanceTo(3600);const e=party.rests.apply(party.rests.finish('owner').recovery).event;
    assert.throws(()=>party.actors[0].tome.conjure(e,chosen),/duplicate custody authority/);
    assert.equal(party.actors[0].tome.view().book,null);
  }
}
console.log('Actual Tome source choice records, authenticated short/long rest, independent prepared origin, one physical custody/material ledger, native cantrip/slot/ritual payment, book replacement/death and unresolved-choice gaps verified. Spell effects are not claimed.');
