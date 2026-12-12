import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
const load=name=>import(pathToFileURL(join(process.argv[2],'adventure',name+'.mjs')));
const {openFrostwing,finishSources,crystals,nextExecutor}=await load('icecrown_finish');
const {openIcecrown}=await load('icecrown');
const {D,L}=await load('icecrown_geometry');
const audit=(h,kind)=>h.session.audit().filter(e=>e.type===kind);
const journal=(h,kind)=>h.frost.journal.filter(e=>e.kind===kind);
function run(h,extra=2){
  h.session.advanceTo(180);
  for(let i=0;i<extra&&h.frost.paused;i++){h.frost.resume(8);h.session.advanceTo(180);}
  assert.deepEqual(h.session.assessment().executionFaults,[]);
  return h.resolution();
}
const owners=h=>crystals.map(id=>h.session.position(id).holder);
const h=openFrostwing();
assert.equal(finishSources.rankEligible,false);
assert.deepEqual(finishSources.weights,{dragon:45,threat:45,'quest-item':10});
assert(finishSources.refs['f2-development'].ref.endsWith('/entries/4'));
assert.equal(finishSources.refs['life-crystals'].sha256.length,64);
assert.deepEqual(owners(h),crystals.map(()=>D));
const start=h.session.verificationHeader();
assert.equal(start.actors[D].state.hp,111);
assert.deepEqual(L.map(id=>start.actors[id].state.hp),[315,315]);
assert.deepEqual(L.map(id=>start.actors[id].state.lr),[4,4]);
assert.deepEqual(L.map(id=>start.actors[id].state.chain),[1,1]);
assert.deepEqual(h.frost.journal[0].order,openIcecrown().frost.journal[0].order);
const originals=h.day.party.slice();
h.session.advanceTo(5);
assert.equal(h.resolution().delivered,false);
assert(h.resolution().chamber.foes.some(e=>e.hp>0));
assert.deepEqual(owners(h),crystals.map(()=>D));
const end=run(h);
assert.equal(end.status,'handed-off');
assert.deepEqual(end.dragon,{hp:222,bonds:'unbound',alive:true});
assert(end.chamber.allDefeated);
assert.equal(end.score,null);
assert.deepEqual(h.day.party,originals);
for(const m of h.party.actors)assert(h.session.ownsActorIO(m.id,m.io));
assert(journal(h,'pc-hit').some(e=>e.raw>0&&e.from>e.hp));
assert(journal(h,'chain').length===2);
assert(journal(h,'attack').some(e=>e.action==='Eldritch Burst'&&e.hit));
const [unbound]=journal(h,'unbound'), [gift]=journal(h,'crystal-gift'), [handoff]=journal(h,'crystal-handoff');
assert(unbound&&gift&&handoff&&unbound.at<gift.at&&gift.at<handoff.at);
const defeated=journal(h,'enemy-defeated');
assert.equal(defeated.length,2);
assert(defeated.every(e=>e.at<=gift.at));
assert(journal(h,'enemy-damage').some(e=>e.by==='Rogue'&&e.amount>0));
const payments=audit(h,'native-step').flatMap(e=>e.payments);
assert(payments.some(e=>e.kind==='Actor.pay'&&e.actorId==='Cleric'&&e.spell==='Mass Heal'));
assert(payments.some(e=>e.kind==='Actor.pay'&&e.actorId==='Wizard'&&['Magic Missile','Disintegrate'].includes(e.spell)));
const rounds=Map.groupBy(audit(h,'native-step'),e=>e.boundary.round);
for(const steps of rounds.values())assert.deepEqual(steps.map(e=>e.boundary.actorId),h.frost.journal[0].order.map(e=>e.id));
const transfers=audit(h,'world').filter(e=>e.detail?.kind?.startsWith('crystal-'));
assert.deepEqual(transfers.map(e=>e.detail.kind),['crystal-gift','crystal-handoff']);
for(const row of transfers)assert.deepEqual(row.effects.map(e=>e.entityId),crystals);
assert.equal(transfers[0].delivered.length,0);
assert.deepEqual(transfers[1].delivered,crystals);
assert.deepEqual(owners(h),crystals.map(()=>nextExecutor));
h.session.advanceTo(240);
assert.equal(journal(h,'crystal-handoff').length,1);

const carryOnly=openFrostwing({delivery:'hold'});
assert.equal(run(carryOnly).status,'in-party-custody');
assert(owners(carryOnly).every(id=>id!==D&&id!==nextExecutor));
assert.equal(journal(carryOnly,'crystal-handoff').length,0);
assert.equal(audit(carryOnly,'world').flatMap(e=>e.delivered).length,0);

const noHeal=openFrostwing({plan:'none'});
assert.equal(run(noHeal).dragon.alive,false);
assert.deepEqual(owners(noHeal),crystals.map(()=>D));
assert.equal(journal(noHeal,'unbound').length,0);
assert.equal(journal(noHeal,'crystal-gift').length,0);
assert(journal(noHeal,'attack').some(e=>e.action==='Eldritch Burst'&&e.target!==D));
const noOffense=openFrostwing({offense:false,rounds:1});
assert.equal(run(noOffense,0).delivered,false);
assert(noOffense.frost.paused);
assert(noOffense.resolution().chamber.foes.some(e=>e.hp>0));
assert.deepEqual(owners(noOffense),crystals.map(()=>D));

const split=openFrostwing({rounds:1});
split.session.advanceTo(180);assert.equal(split.session.now,5);
split.frost.resume(7);run(split);
assert.deepEqual(split.frost.journal,h.frost.journal);

// F1 exercise: keep incoming identity and HP as each real movement edge commits.
// A retreat is not a kill, and no gift is due just because a door was crossed.
let crossingTrace;
for(const seed of [1,2,3,4,5,6,7,8]){
  const f=openFrostwing({seed,pursuit:true,rounds:8});
  const before=f.session.verificationHeader();
  assert.deepEqual(before.groups.pursuers.map(id=>before.actors[id].state.hp),[262,168,168]);
  run(f);
  const edge=audit(f,'world').find(e=>e.effects?.some(x=>x.edgeId==='F1-south-to-F2'&&x.ids.includes('Svalna')));
  if(!edge)continue;
  crossingTrace=f;
  const killed=journal(f,'enemy-defeated').filter(e=>e.id.startsWith('abomination'));
  assert.equal(killed.length,2);
  // Ten initiative slots share six integer seconds. A kill, the order and
  // the crossing can share a timestamp, but never reverse their event order.
  const trace=f.frost.journal;
  const [order]=journal(f,'retreat-ordered');
  const passage=journal(f,'pursuit-crossing').find(e=>e.id==='Svalna');
  assert(order&&passage&&passage.at===edge.at&&passage.owner==='Svalna');
  assert(killed.every(e=>trace.indexOf(e)<trace.indexOf(order)&&e.at<=order.at));
  assert(trace.indexOf(order)<trace.indexOf(passage)&&order.at<=passage.at);
  assert.deepEqual(edge.changes.find(x=>x.id==='Svalna'),{id:'Svalna',at:'F2',from:'F1',holder:null,oldHolder:null});
  assert(edge.before.Svalna.state.hp>0);
  assert.equal(edge.before.Svalna.state.hp,edge.after.Svalna.state.hp);
  assert(audit(f,'world').some(e=>e.at>=edge.at&&e.effects?.some(x=>x.edgeId==='F1-south-to-F2'&&x.ids.some(id=>id!=='Svalna'))));
  assert(journal(f,'attack').some(e=>e.id.startsWith('abomination')));
  break;
}
assert(crossingTrace,'F1 must exercise the actual pursuit route');
console.log(JSON.stringify({f2:end.status,gift:gift.at,handoff:handoff.at,pursuit:crossingTrace.resolution().status,
  crossings:journal(crossingTrace,'pursuit-crossing').map(e=>[e.id,e.at])}));
