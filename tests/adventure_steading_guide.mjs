import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const [dir, mode='complete'] = process.argv.slice(2);
const load = name => import(pathToFileURL(`${dir}/adventure/${name}.mjs`));
const {openSteadingGuide, MAP} = await load('steading_guide');
const {assessSteadingGuide} = await load('steading_guide_policy');
const {EPOCH} = await load('steading_turns');
const {distance} = await load('steading_geometry');
const local = t => t.player.view('wizard').observation.visible.local;
const state = t => t.referee.registry.status();
const clean = t => assert.deepEqual(t.session.assessment().executionFaults, []);
const stock = t => t.referee.stock.inventory;
const history = t => t.referee.registry.history;

function until(t, condition, limit=EPOCH+10800) {
  const p=t.player;
  while (p.active() && !condition() && p.now()<limit) p.wait(Math.min(p.now()+6,limit));
  assert(condition(), JSON.stringify({at:p.now(), stop:state(t).stopReason, material:state(t).material, faults:t.session.assessment().executionFaults}));
}
function enter(t) { t.player.prepare(); t.player.enter(); }
function sendScout(t) {
  until(t,()=>local(t).knowledge.haltedForces.length===2,EPOCH+6600);
  t.player.order('wizard',{goal:'explore'});
}
function complete() {
  const t=openSteadingGuide({seed:2}), p=t.player, g=t.referee.registry;
  const roster=t.party.actors.map(m=>[m.actor,m.io]);
  const paper=()=>stock(t).inspect(MAP);
  const handlings=()=>stock(t).history().filter(e=>e.itemId===MAP);
  enter(t); sendScout(t);
  until(t,()=>paper().holder==='wizard');
  const h=history(t), shim=h.find(e=>e.placementCheck), opened=h.find(e=>e.action==='open cask by hand');
  assert(shim.placementCheck.passed && shim.placementCheck.dc===15 && shim.channel==='main');
  assert(stock(t).history().some(e=>e.itemId===shim.itemId && e.actionId===shim.inventoryActionId && e.holder===null));
  assert(opened && opened.at>shim.at && opened.channel==='main');
  assert(h.some(e=>e.gate==='pit-cover' && e.id==='wizard' && e.feet>=15 && e.cost<=e.budget));
  assert(!h.some(e=>e.action==='Mage Hand' || e.action==='control Mage Hand'));
  assert.equal(state(t).mapReceipt,null,'acquisition is not delivery');

  // These changes use native own turns; the two ground positions in between
  // are referee fixture variations, not claimed spell/movement actions.
  p.order('wizard',{goal:'hold',mapHandling:'stow'});
  until(t,()=>!paper().held);
  assert.equal(paper().holder,'wizard','stowing does not abandon an item');
  p.order('wizard',{mapHandling:'drop'});
  until(t,()=>paper().holder===null);
  const actualDrop=[...g.ground.get(MAP)];
  assert.equal(state(t).mapReceipt,null);
  g.ground.set(MAP,[-94,255,-30]);
  p.order('wizard',{mapHandling:'take'});
  p.wait(p.now()+12);
  assert.equal(paper().holder,null);
  assert.deepEqual(handlings().map(e=>e.kind),['take','stow','drop']);
  g.ground.set(MAP,actualDrop.map((v,i)=>i===1?v-4:v));
  until(t,()=>paper().holder==='wizard');
  assert(!g.ground.has(MAP));

  const liaison=g.byId.get('camp-guide-01'), normal=[...liaison.xy];
  liaison.xy=[710,-960,0]; // authorized NPC is out of reach, not replaced by a PC
  p.order('wizard',{goal:'explore'}); // actual reading, then inherited return
  until(t,()=>state(t).pcs.find(x=>x.id==='wizard').node==='camp');
  p.wait(p.now()+12);
  assert.equal(paper().holder,'wizard');
  assert.equal(state(t).mapReceipt,null,'arrival with an unread-to-recipient map is not delivery');
  liaison.xy=normal;
  until(t,()=>state(t).mapReceipt!==null);
  const receipt=state(t).mapReceipt;
  assert.equal(receipt.recipient,liaison.id);
  assert.equal(receipt.itemId,MAP);
  assert(h.some(e=>e.action==='movement' && e.id===liaison.id && e.feet>0));
  assert(h.some(e=>e.action==='present locator' && e.holder===null && e.at<=receipt.at && distance(e.point,receipt.point)<1e-8));
  assert(t.session.audit().some(e=>e.effects?.some(o=>o.subject===MAP && o.value==='reliable-location') &&
    e.effects.some(o=>o.subject===liaison.id && o.field==='accepted-locator-source' && o.value===MAP) &&
    e.effects.some(o=>o.subject===liaison.id && o.value==='accepted-usable-location')));
  assert(h.some(e=>e.action==='movement' && e.gate==='pit-cover' && e.to[0]<e.from[0]));
  clean(t);
  for(const [i,m] of t.party.actors.entries()) {
    assert.equal(m.actor,roster[i][0]); assert.equal(m.io,roster[i][1]);
    assert(t.session.ownsActorIO(m.id,m.io));
  }
  assert.deepEqual(t.session.verificationHeader().groups['locator-evidence'],[MAP]);
  assert(!t.session.verificationHeader().positions.some(e=>e.id===MAP));
  until(t,()=>!p.active());
  assert.equal(t.result().score,null);
  t.session.advanceTo(t.session.verificationHeader().deadline.at);
  const task=assessSteadingGuide(t);
  assert.deepEqual(task.parts.map(x=>[x.id,...x.weight,x.value]),[['stopped',90,1,1],['locator',10,1,true]],JSON.stringify(task));
  console.log(JSON.stringify({receipt,at:p.now(),task:task.value}));
}
function fall() {
  const t=openSteadingGuide({seed:1}); enter(t); sendScout(t);
  const h=history(t);
  until(t,()=>h.some(e=>e.action==='D33 shim gives way'));
  const slip=h.find(e=>e.action==='D33 shim gives way');
  assert(slip && slip.to[2]===slip.from[2]-30 && slip.lid==='snapped-shut');
  assert(h.some(e=>e.placementCheck && !e.placementCheck.passed && e.at<slip.at));
  for (const type of ['bludgeoning','piercing','poison']) assert(h.some(e=>e.type===type && e.at===slip.at && e.action==='damage'));
  assert(state(t).forces.every(x=>x.halted));
  assert.equal(stock(t).inspect(MAP).holder,null);
  assert.equal(state(t).mapReceipt,null);
  assert(state(t).material.some(x=>x.reason.includes('remains in the closed 30-foot pit')));
  assert(!t.referee.registry.doors.get('pit-cover').open);
  clean(t);
}
function variants() {
  const t=openSteadingGuide({access:'hand',localWatch:true}), p=t.player;
  for(const id of p.ids) p.order(id,{watchPoint:'road'});
  enter(t);
  const onRoad=e=>e.action==='actual gate departure' && e.force===2;
  until(t,()=>history(t).some(onRoad),EPOCH+1000);
  const h=history(t), departure=h.find(onRoad), relay=h.find(e=>e.action==='alarm-received' && e.recipient===departure.id);
  assert(relay && relay.at<departure.at && departure.permission===Math.max(EPOCH+600,relay.at)+18);
  assert(departure.at>=departure.permission && departure.at<EPOCH+6000);
  assert.equal(state(t).mapReceipt,null);
  clean(t);
  console.log(JSON.stringify({relay,departure}));
}
function split() {
  const t=openSteadingGuide({access:'hand',variant:'split'}); enter(t);
  until(t,()=>state(t).forces[1].passed.length>0,EPOCH+6600);
  assert(state(t).forces[0].halted);
  assert(!state(t).forces[1].halted);
  assert(t.player.active(),'the missed sortie did not erase the possibility of the independent locator');
  assert.equal(state(t).mapReceipt,null);
  assert(history(t).some(x=>x.gate==='yard-east-door'&&x.id.includes('u11')));
  clean(t);
}
assert(Object.hasOwn({complete,fall,variants,split},mode));
({complete,fall,variants,split})[mode]();
