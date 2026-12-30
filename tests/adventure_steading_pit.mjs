import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';

const [dir, mode] = process.argv.slice(2);
const load = name => import(pathToFileURL(`${dir}/adventure/${name}.mjs`));
const {openSteadingGuide, MAP} = await load('steading_guide');
const {EPOCH} = await load('steading_turns');
const {makeGeometry} = await load('steading_geometry');
const bank = 'secretDoorEast';
const bankPoint = makeGeometry().points[bank];
const registry = t => t.referee.registry;
const wizard = t => registry(t).byId.get('wizard');
const casts = t => registry(t).history.filter(e=>e.action==='Dimension Door');
const pitGaps = t => registry(t).status().material.filter(e=>e.reason.startsWith('D33:'));
const clean = t => assert.deepEqual(t.session.assessment().executionFaults, []);
const slots = t => t.party.actors[0].io.snapshot().state.slots;
const usedFourth = before => before.map((n,i)=>n-Number(i===3));

function contrast() {
  const t=openSteadingGuide({variant:'split',seed:786539,arrowCount:13,access:'foot'});
  const p=t.player, g=registry(t), w=wizard(t), h=g.history, inventory=t.referee.stock.inventory;
  const paper=()=>inventory.inspect(MAP);
  const paperStart=paper(), paperPoint=[...g.ground.get(MAP)];
  p.prepare(); p.enter();
  let ordered=false;
  while (p.active() && p.now()<10566) {
    p.wait(p.now()+6);
    if (!ordered && (p.now()===EPOCH+6600 || p.view('wizard').observation.visible.local.knowledge.haltedForces.length===2)) {
      p.order('wizard',{goal:'explore'}); ordered=true;
    }
  }
  assert.equal(p.now(),10566);
  assert(ordered && p.active());
  const s=g.status(), place=h.find(e=>e.placementCheck), slip=h.find(e=>e.action==='D33 shim gives way');
  assert.deepEqual(s.forces.map(f=>[f.halted,f.passed.length]),[[true,0],[false,4]]);
  assert.deepEqual([place.at,place.placementCheck.dc,place.placementCheck.total,place.placementCheck.passed],[10557,15,6,false]);
  assert.deepEqual([slip.at,slip.falling,slip.spikes,slip.resist.passed,slip.poison],[10563,7,11,false,20]);
  assert.deepEqual(w.xy,slip.to);
  assert.equal(w.node,'d33-pit-floor');
  assert(w.actor.prone && !g.doors.get('pit-cover').open);
  assert.equal(w.actor.hp,30);
  assert.equal(w.actor.con,'Invisibility');
  assert.equal(inventory.inspect('d33-shim-spike').holder,null);
  assert.deepEqual(casts(t),[]);
  const before=slots(t);
  p.wait(p.now()+6);
  const [escaped]=casts(t);
  assert.deepEqual([escaped.at,escaped.rank,escaped.channel,escaped.arrived,escaped.movement],[10569,4,'main',true,0]);
  assert.deepEqual(escaped.from,slip.to);
  assert.deepEqual(escaped.to,bankPoint);
  assert.deepEqual(w.xy,bankPoint);
  assert.equal(w.node,bank);
  assert.equal(w.actor.hp,30);
  assert(h.some(e=>e.action==='stand' && e.id===w.id && e.at===escaped.at && e.cost===15));
  assert(!w.actor.prone && !g.doors.get('pit-cover').open);
  assert(h.some(e=>e.action==='invisibility-ended-for-target' && e.id===w.id && e.at===escaped.at));
  assert(!w.actor.con && !g.effects.current('Invisibility').some(e=>e.targets.has(w.id)));
  assert.deepEqual(slots(t),usedFourth(before));
  assert.equal(escaped.sourceRef,'5etools-src/data/spells/spells-xphb.json#/spell/99');
  assert(t.session.audit().some(e=>e.actorId===w.id && e.startedAt===escaped.at &&
    e.payment?.claim==='Dimension Door' && e.payment.paid && e.payment.cost.main===1 &&
    e.boundary?.kind==='turn' && e.boundary.index===0));
  while (p.active() && w.node!=='camp' && p.now()<EPOCH+10800) p.wait(p.now()+6);
  assert.equal(w.node,'camp',JSON.stringify(g.status().material));
  assert(h.some(e=>e.action==='movement' && e.id===w.id && e.at>escaped.at));
  assert.equal(casts(t).length,1);
  assert.deepEqual(g.status().forces,s.forces);
  assert.deepEqual(g.ground.get(MAP),paperPoint);
  assert.deepEqual(paper(),paperStart);
  assert(!g.status().mapOpened && !g.status().mapUnveiled && g.status().mapReceipt===null);
  assert(!h.some(e=>['read acquired map','present locator','usable-locator-received'].includes(e.action)));
  assert.deepEqual(pitGaps(t),[]);
  clean(t);
  console.log(JSON.stringify({fall:slip.at,escape:escaped.at,returnAt:p.now(),hp:w.actor.hp,locator:null}));
}

// Referee fixture: only the earlier corridor approach is skipped. The
// original wizard visits the bank and plays actual turns through the fall.
function atFall(setup=()=>{}) {
  const t=openSteadingGuide({seed:1}), p=t.player, g=registry(t), w=wizard(t);
  p.prepare(); p.enter();
  Object.assign(w,{xy:[...bankPoint],node:bank,area:'treasure'});
  Object.assign(g.doors.get('d33-secret'),{open:true,revealed:true});
  setup(t,w);
  p.wait(EPOCH+6);
  p.order('wizard',{goal:'explore'});
  while (p.active() && w.node!=='d33-pit-floor' && p.now()<EPOCH+90) p.wait(p.now()+6);
  assert.equal(w.node,'d33-pit-floor');
  assert(!g.doors.get('pit-cover').open);
  return t;
}

function guards() {
  {
    const t=atFall((_,w)=>w.actor.slots.fill(0,3)); // fixture: higher slots already spent
    const p=t.player, before=slots(t), point=[...wizard(t).xy];
    p.wait(p.now()+12);
    assert(p.active());
    assert.deepEqual(casts(t),[]);
    assert.deepEqual(slots(t),before);
    assert.deepEqual(wizard(t).xy,point);
    assert.match(pitGaps(t)[0].reason,/no payable prepared Dimension Door/);
    clean(t);
  }
  {
    const t=atFall(), p=t.player, g=registry(t), w=wizard(t), before=slots(t);
    const point=[...w.xy];
    // Fixture: a temporary Silence at the actual origin and then a creature
    // in the remembered destination. Neither grants the wizard new knowledge.
    g.effects.add('Silence',g.byId.get('cleric'),p.now()+12,{centre:point});
    p.wait(p.now()+6);
    assert.match(pitGaps(t)[0].reason,/verbal component.*Silence/);
    assert.deepEqual(casts(t),[]);
    assert.deepEqual(slots(t),before);
    p.order('rogue',{main:'wait'});
    Object.assign(g.byId.get('rogue'),{xy:[...bankPoint],node:bank,area:'treasure'});
    const hp=w.actor.hp;
    p.wait(p.now()+12);
    const [cast]=casts(t), hit=g.history.find(e=>e.action==='damage' && e.cause==='Dimension Door');
    assert.equal(casts(t).length,1);
    assert.equal(cast.arrived,false);
    assert.deepEqual(cast.destination,bankPoint);
    assert.deepEqual(w.xy,point);
    assert.deepEqual(slots(t),usedFourth(before));
    assert(hit.at===cast.at && hit.type==='force' && hit.amount>=4 && hit.amount<=24);
    assert.equal(w.actor.hp,hp-hit.amount);
    assert.match(pitGaps(t)[0].reason,/occupied landing/);
    clean(t);
  }
  {
    const t=atFall((t,w)=>{w.actor.hp=20; registry(t).gift.used=true;}); // fixture: wounded; shared protection spent
    const p=t.player, w=wizard(t), before=slots(t);
    assert.equal(w.actor.hp,0);
    assert(!w.actor.dead);
    assert.match(pitGaps(t)[0].reason,/unable to self-cast/);
    p.wait(p.now()+6);
    assert(registry(t).history.some(e=>e.action==='native death save resolved' && e.id===w.id));
    assert.deepEqual(casts(t),[]);
    assert.deepEqual(slots(t),before);
    clean(t);
  }
}

assert(Object.hasOwn({contrast,guards},mode));
({contrast,guards})[mode]();
