// Actual common-party combatPrice/Actor.can/pay seam. No Tome effect or
// automatic damage selection is claimed by this transaction-only probe.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const [root]=process.argv.slice(2),load=n=>import(pathToFileURL(root+'/adventure/'+n+'.mjs'));
const {openPartyBattle}=await load('party_battle'),{observeDuring}=await load('native-battle');
const {createCastingInventory}=await load('casting_inventory');
const packet=JSON.parse(readFileSync(root+'/packet.json'));
const ids=['Wizard','Cleric','Warlock','Rogue'];let h;
const clock=()=>h?.session.now??0,locate=id=>h?.session.position(id).at??'camp';
const inventory=createCastingInventory({clock,locate,withinReach:({actorId,recipientId,at})=>locate(actorId)===(recipientId?locate(recipientId):at),accepts:()=>true,
  actors:ids.map(id=>({id,hands:2,canSpeak:true,wearingArmor:id!=='Wizard',sourceRef:'test:actual-tome-party-equipment'})),items:[]});
h=openPartyBattle({members:ids.map(id=>({id,pick:`${id}:1:0:0:0:0`,zone:'camp',lastLongRestFinished:null,inventory:inventory.forActor(id)})),seed:17,
  scene:{zones:[{id:'camp',sourceRef:'test:actual-tome-party-equipment'}],
    adapters:inventory.adapters({edition:'source-tome-test',sourceRef:'test:complete-cooperative-utilize',testRefs:['tests/adventure_pact_tome_battle.mjs'],timing:()=>({channel:'main',duration:6})}),
    geometry:{sense:()=>({at:'camp'})}}});
inventory.bindSession(h.session);
const m=h.party.actors.find(m=>m.id==='Warlock'),actor=m.actor,io=m.io;
const roster=h.party.actors.map(m=>({...m,sourceRef:m.selection,payRef:`${h.party.edition}:${packet.nativePath}#Actor.pay`}));
const quote=n=>observeDuring(roster,[],()=>actor.can(n));
assert.equal(quote('Fire Bolt'),null);
assert.ok(m.sourceInventory.some(g=>g.resource==='Fire Bolt'&&g.basis==='pact-tome'&&g.families.includes('cantrip')),'the initial static map already contains the future independent source');
h.party.rests.begin('Warlock','long');h.session.advanceTo(h.party.rests.nextBoundary('Warlock'));
const event=h.party.rests.apply(h.party.rests.finish('Warlock').recovery).event;
const created=m.tome.conjure(event,{cantrips:['Fire Bolt|XPHB','Guidance|XPHB','Light|XPHB'],rituals:['Find Familiar|XPHB','Detect Magic|XPHB']});
assert.equal(event.at,28800);assert.equal(event.recoveryEvidence.method,'Actor.rest');
assert.equal(m.actor,actor);assert.equal(m.io,io);assert.ok(!actor.p.known.has('Fire Bolt'));
assert.ok(actor.prepared.has('Fire Bolt'));assert.deepEqual(quote('Fire Bolt'),['cantrip',0]);
const slots=actor.slots.slice(),payments=[];
observeDuring(roster,payments,()=>assert.equal(actor.pay('Fire Bolt',actor.can('Fire Bolt')),true));
assert.deepEqual(actor.slots,slots);assert.equal(payments[0].spell,'Fire Bolt');assert.equal(payments[0].family,'cantrip');
assert.equal(payments[0].actorSource,m.selection);
assert.deepEqual(quote('Detect Magic'),['slot',1],'unsupported historical mastery marker must fall back to a genuine source Tome slot grant');
observeDuring(roster,payments,()=>assert.equal(actor.pay('Detect Magic',actor.can('Detect Magic')),true));
assert.equal(actor.slots[0],slots[0]-1);assert.equal(payments.at(-1).family,'slot');
const g=m.sourceInventory.find(g=>g.resource==='Detect Magic'&&g.basis==='pact-tome');assert.equal(g.ruleRef.name,'Pact of the Tome');
const [ticket]=h.session.quotes('Warlock',{adapterId:'inventory:give',itemId:created.bookId,to:'Rogue'});h.session.start(ticket);h.session.advanceTo(ticket.at+ticket.duration);
assert.equal(quote('Guidance'),null,'losing the book revokes even the old raw Guidance marker through the source combat guard');
assert.equal(quote('Fire Bolt'),null);assert.ok(!actor.prepared.has('Detect Magic'));
assert.deepEqual(quote('Eldritch Blast'),['cantrip',0]);assert.equal(actor.slots[0],slots[0]-1);
assert.deepEqual(h.session.assessment().executionFaults,[]);
console.log('Initial static combat grant map accepts later real Tome choices through live source IO and revokes them on loss. Source payments verified; no Guidance, familiar, damage effect or strategy implementation claimed.');
