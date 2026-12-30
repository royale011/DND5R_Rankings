import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const [dir,mode]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const {openPartyBattle}=await load('party_battle'),{createCastingInventory}=await load('casting_inventory');
const packet=JSON.parse(readFileSync(dir+'/packet.json'));
let h;const ids=['wizard','cleric','warlock','rogue'],classes=['Wizard','Cleric','Warlock','Rogue'];
const clock=()=>h?.session.now??0,locate=id=>h?.session.position(id).at??'camp';
const inventory=createCastingInventory({clock,locate,withinReach:({actorId,recipientId,at})=>locate(actorId)===(recipientId?locate(recipientId):at),accepts:()=>true,
 actors:ids.map(id=>({id,hands:2,canSpeak:true,wearingArmor:id!=='wizard',sourceRef:'test:bounded-shared-workbench-within-five-feet'})),items:[]});
const cast={id:'payment-only',edition:'test:actual-initial-invocations',sourceRef:'test:source-cast-transaction-only',testRefs:['tests/adventure_warlock_initial.mjs'],propose:()=>[],
 precheck:(o,d)=>h.party.actors.find(m=>m.id===o.actorId).io.plan(o,d),begin:()=>({ok:true}),resolve:()=>({ok:true})};
h=openPartyBattle({members:ids.map((id,i)=>({id,pick:`${classes[i]}:11:0:0:0:0`,zone:'camp',inventory:inventory.forActor(id),lastLongRestFinished:null})),seed:17,
 scene:{zones:[{id:'camp',sourceRef:'test:bounded-workbench'}],adapters:[cast,...inventory.adapters({edition:'test:actual-initial-invocations',sourceRef:'test:explicit-utilize-work',testRefs:['tests/adventure_warlock_initial.mjs'],timing:()=>({channel:'main',duration:6})})],geometry:{sense:()=>({at:'camp'})}}});
inventory.bindSession(h.session);const m=h.party.actors[2],a=m.actor,io=m.io,originalSlots=a.slots.slice(),beforeKnown=[...a.p.known];
const own=()=>{h.session.scheduleOwnTurn({actorId:m.id,at:h.session.nextOwnTurnAt(m.id),sourceRef:h.session.ownTurnEvidence().rules.yourTurn.sourceId});h.session.advanceTo(h.session.nextOwnTurnAt(m.id));};
assert.equal(m.tome.view().invocations.known.length,7);
assert.equal(m.tome.view().invocations.unresolvedPositions,0);assert.equal(m.tome.view().book,null);
assert(m.sourceInventory.some(g=>g.resource==='Gift of the Protectors'&&g.sourceRef.pointer==='/optionalfeature/98'));
assert(m.sourceInventory.some(g=>g.resource===(mode==='chain'?'Pact of the Chain':'Mask of Many Faces')&&g.handler===null),'selected unbound effect is recorded, not assumed unselected');
const g=m.sourceInventory.find(g=>g.resource==='Guidance'&&g.basis==='pact-tome');assert(g);
const req={actorId:m.id,claim:{spell:'Guidance',grantId:g.grantId,route:'cantrip',rank:0}};
assert.equal(io.enumerate(req,io.snapshot()).length,0,'a selection journal is not an existing book');
h.party.rests.begin(m.id,'short');h.session.advanceTo(3600);
const e=h.party.rests.apply(h.party.rests.finish(m.id).recovery).event;
const cantrips=['Guidance|XPHB','Resistance|XPHB','Spare the Dying|XPHB'];
if(mode==='chain'){
 const before=io.snapshot(),events=inventory.history();
 assert.throws(()=>m.tome.conjure(e,{cantrips,rituals:['Detect Magic|XPHB','Find Familiar|XPHB']}),/execution gap.*preparation overlap/);
 assert.deepEqual(io.snapshot(),before);assert.deepEqual(inventory.history(),events);assert.equal(m.tome.view().book,null);
}
const made=m.tome.conjure(e,{cantrips,rituals:['Detect Magic|XPHB',mode==='chain'?'Alarm|XPHB':'Find Familiar|XPHB']});
assert.equal(e.at,3600);assert.equal(e.kind,'short-rest');assert.equal(m.actor,a);assert.equal(m.io,io);
assert.deepEqual([...a.p.known],beforeKnown);assert(a.prepared.has('Guidance'));assert.equal(m.tome.view().book.id,made.bookId);
own();const q=h.session.quotes(m.id,{adapterId:'payment-only',spell:'Guidance',grantId:g.grantId,route:'cantrip',rank:0})[0];assert(q);
const used=h.session.start(q);h.session.advanceTo(3606);assert(h.session.audit().some(x=>x.actionId===used&&x.type==='completion'));
assert.deepEqual(a.slots,originalSlots);assert.equal(a.slotTurn,false);
own();const give=h.session.quotes(m.id,{adapterId:'inventory:give',itemId:made.bookId,to:'rogue'})[0];h.session.start(give);h.session.advanceTo(3612);
assert.equal(inventory.inspect(made.bookId).holder,'rogue');assert(!a.prepared.has('Guidance'));assert.equal(io.enumerate(req,io.snapshot()).length,0);
assert.deepEqual([...a.p.known],beforeKnown);assert.deepEqual(a.slots,originalSlots);assert.equal(h.session.assessment().scorable,true);
assert.equal(packet.selections['Warlock:11:0:0:0:0'].tome.invocations.record.kind,'explicit-new-initial-choices');
console.log('T3 explicit seven-invocation selection, actual same-Actor short rest/book creation, real own main payment and shared inventory loss passed. This is transaction/lifetime evidence, not spell or Gift effect execution.');
