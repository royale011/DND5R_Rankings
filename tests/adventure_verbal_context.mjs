// The scene callback models only an explicit environment permission. These
// checks do not claim the area, duration or concentration effects of Silence.
import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [dir]=process.argv.slice(2),load=n=>import(pathToFileURL(dir+'/adventure/'+n+'.mjs'));
const [{openPartyBattle},{createCastingInventory}]=await Promise.all([load('party_battle'),load('casting_inventory')]);
const ids=['Wizard','Cleric','Warlock','Rogue'],ref='fixture:current-verbal-environment';
function fixture({initialVoice=true,callback=true}={}) {
  let h,permitted=true;const clock=()=>h?.session.now??0;
  const inventory=createCastingInventory({clock,locate:()=> 'camp',withinReach:()=>true,accepts:()=>false,
    ...(callback?{canSpeakAt:id=>id==='Wizard'?permitted:true}:{}),
    actors:ids.map(id=>({id,hands:2,canSpeak:id==='Wizard'?initialVoice:true,wearingArmor:id!=='Wizard',sourceRef:ref})),
    items:ids.map(id=>({id:'pouch:'+id,kind:'component-pouch',holder:id,sourceRef:ref+'#existing-pouch'}))});
  let members;
  const cast={id:'source-cast',edition:ref,sourceRef:ref,testRefs:['tests/adventure_verbal_context.mjs'],propose:()=>[],
    precheck(o,d){return members.get(o.actorId).io.plan(o,d);},begin:()=>({ok:true}),resolve:()=>({ok:true})};
  const environment={id:'environment',edition:ref,sourceRef:ref,testRefs:['tests/adventure_verbal_context.mjs'],propose:()=>[],
    precheck(){throw Error('authority-only environment event');},begin:()=>({ok:false}),resolve:()=>({ok:false}),
    world(ctx){assert.equal(typeof ctx.attempt.permitted,'boolean');return {ok:true,apply:true};},
    apply(ctx){permitted=ctx.attempt.permitted;}};
  h=openPartyBattle({seed:91,members:ids.map(id=>({id,pick:`${id}:1:0:0:0:0`,zone:'camp',
    inventory:inventory.forActor(id),lastLongRestFinished:null})),
    scene:{zones:[{id:'camp',sourceRef:ref}],adapters:[cast,environment],geometry:{sense:()=>({at:'camp'})}}});
  members=new Map(h.party.actors.map(m=>[m.id,m]));inventory.bindSession(h.session);
  const w=members.get('Wizard');
  function ownTurn(){const at=h.session.nextOwnTurnAt(w.id);h.session.scheduleOwnTurn({actorId:w.id,at,sourceRef:ref+'#own-window'});h.session.advanceTo(at);}
  function change(value){h.session.schedule({at:h.session.now,adapterId:'environment',sourceRef:ref,permitted:value});h.session.advanceTo(h.session.now);}
  const claim=name=>{const g=w.sourceInventory.find(g=>g.resource===name&&g.families.includes('cantrip'));assert(g,name);
    return {spell:name,grantId:g.grantId,route:'cantrip',rank:0};};
  const offers=c=>w.io.enumerate({actorId:w.id,claim:c},w.io.snapshot());
  return {h,w,inventory,ownTurn,change,claim,offers,unknown:()=>{permitted=null;}};
}

test('actual environmental speech denial blocks V, keeps non-V legal and does not apply Incapacitated',()=>{
  const f=fixture();f.ownTurn();const light=f.claim('Light'),minor=f.claim('Minor Illusion');
  const old=f.h.session.quotes('Wizard',{adapterId:'source-cast',...light})[0];assert(old);
  const originalIO=f.w.io,originalActor=f.w.actor,slots=f.w.actor.slots.slice();f.change(false);
  assert.equal(f.w.io.snapshot().state.inventory.canSpeak,false);assert.equal(f.w.io.snapshot().state.incapacitated,false);
  assert.deepEqual(f.offers(light),[]);assert.throws(()=>f.h.session.start(old),/stale quote version/);
  const nonverbal=f.offers(minor);assert(nonverbal.length);assert.equal(nonverbal[0].cost.cast.components.verbal,false);
  const q=f.h.session.quotes('Wizard',{adapterId:'source-cast',...minor})[0];assert(q);
  f.h.session.start(q);f.h.session.advanceTo(6);
  assert(f.h.session.audit().some(e=>e.type==='payment'&&e.actorId==='Wizard'&&e.accepted===true));
  assert.equal(f.w.actor,originalActor);assert.equal(f.w.io,originalIO);assert.deepEqual(f.w.actor.slots,slots);
  assert.equal(f.h.session.assessment().executionFaults.length,0);
});

test('the same current context is checked at low-level source IO payment, not only the scene spell adapter',()=>{
  const f=fixture();f.ownTurn();const claim=f.claim('Light'),before=f.w.io.snapshot(),q=f.offers(claim)[0];assert(q);
  f.change(false);assert.equal(f.w.io.commit({actorId:'Wizard',claim},{...q,expectedVersion:before.version}),false);
  assert.deepEqual(f.w.actor.slots,before.state.slots);assert.equal(f.w.actor.spent,before.state.spent);
  f.change(true);assert.equal(f.w.io.snapshot().state.inventory.canSpeak,true);assert(f.offers(claim).length);
});

test('shared self-Mage-Armor entry obeys the same V condition and can cast after the environment permits it',()=>{
  const f=fixture();f.ownTurn();const before=f.w.actor.slots[0];
  assert(f.h.session.view('Wizard').attempts.some(a=>a.adapterId==='self-mage-armor'));
  f.change(false);assert(!f.h.session.view('Wizard').attempts.some(a=>a.adapterId==='self-mage-armor'));
  assert.throws(()=>f.h.session.quotes('Wizard',{adapterId:'self-mage-armor'}),/no legal self Mage Armor/);
  assert.equal(f.w.actor.slots[0],before);f.change(true);
  const q=f.h.session.quotes('Wizard',{adapterId:'self-mage-armor'})[0];assert(q);
  f.h.session.start(q);f.h.session.advanceTo(6);assert.equal(f.w.actor.slots[0],before-1);
  const ac=f.w.actor.p.ac;f.change(false);assert.equal(f.w.actor.p.ac,ac,'losing speech does not itself end the already-cast armor');
});

test('environment cannot grant missing initial voice; absence of a hook preserves the original condition',()=>{
  const f=fixture({initialVoice:false});f.ownTurn();assert.deepEqual(f.offers(f.claim('Light')),[]);
  assert(f.offers(f.claim('Minor Illusion')).length);assert.equal(f.w.io.snapshot().state.incapacitated,false);
  const ordinary=fixture({callback:false});ordinary.ownTurn();ordinary.change(false);
  assert.equal(ordinary.w.io.snapshot().state.inventory.canSpeak,true,'unbound environment events do not silently become a permission hook');
  assert(ordinary.offers(ordinary.claim('Light')).length);
});

test('queries do not change resources, clock or stock; missing environment binding is a stated Gap',()=>{
  const f=fixture();f.ownTurn();f.change(false);
  const before=f.w.io.snapshot(),at=f.h.session.now,history=f.inventory.history(),claim=f.claim('Minor Illusion');
  for(let i=0;i<5;i++){f.offers(claim);f.h.session.view('Wizard');}
  assert.deepEqual(f.w.io.snapshot(),before);assert.equal(f.h.session.now,at);assert.deepEqual(f.inventory.history(),history);
  f.unknown();assert.throws(()=>f.w.io.snapshot(),/execution gap: current verbal environment is unbound/);
  assert.deepEqual(f.w.actor.slots,before.state.slots);assert.equal(f.w.actor.spent,before.state.spent);
});
