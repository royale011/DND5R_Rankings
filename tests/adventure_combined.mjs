// Real source bundle. No mocked Actors, spell slots, arena outcome or RNG.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const [dir,parent]=process.argv.slice(2);
const load=(root,file)=>import(pathToFileURL(`${root}/${file}.mjs`));
const {openCombinedRoute,runCombinedRoute,AdventureSession}=await load(dir,'combined_route');
const {AdventureSession:NativeSession}=await load(parent,'adventure/session');
const {Actor,Day}=await load(parent,'adventure/native-battle');
assert.equal(AdventureSession,NativeSession);
const W='Wizard';
const action=(r,adapter,id=W,match=()=>true)=>{
  const d=r.view(id).attempts.find(d=>d.adapterId===adapter && match(d));
  assert.ok(d,`expected ${id}: ${adapter}`);return d;
};
const snap=r=>Object.fromEntries(r.party.actors.map(m=>[m.id,m.io.snapshot().state]));
const rows=(r,adapter,type)=>r.session.audit().filter(e=>e.adapterId===adapter && e.type===type);
const view=r=>r.party.actors.map(m=>r.view(m.id));
const refs=r=>r.party.actors.map(m=>[m.actor,m.io,m.actor.p]);
function same(r,original){
  assert.equal(r.party.clock(),r.session.now);
  assert.ok(Math.abs(r.day.hours*3600-r.session.now)<1e-7);
  for(const [i,m] of r.party.actors.entries()){
    const [actor,io,profile]=original[i];
    assert.equal(m.actor,actor);assert.equal(m.io,io);assert.equal(m.actor.p,profile);
    assert.equal(r.day.party[i],actor);assert.equal(actor.sccDay,r.day);
    assert.equal(actor.w,r.day.w);
    const own=r.view(m.id).observation.own.state;
    assert.equal(own.hp,actor.hp);assert.deepEqual(own.slots,actor.slots);
    assert.deepEqual(own.prepared,[...m.access().prepared].sort());
  }
}
const r=openCombinedRoute(),s=r.session,w=r.party.actors[0],original=refs(r),initial=snap(r),initialView=view(r);
const {item,receiver,court,receiptSite,collectAt}=r.goal;
assert.ok(s instanceof NativeSession && r.day instanceof Day);
assert.equal(r.party.edition,parent.split('/').at(-1));
assert.equal(s.manifest().sourceSnapshot,r.party.sourceSnapshot);
assert.deepEqual(r.party.actors.map(m=>m.identity),['Wizard','Cleric','Warlock','Rogue']);
assert.ok(r.party.actors.every(m=>m.actor instanceof Actor && m.actor.p.level===13));
assert.ok(s.manifest().adapters.some(a=>a.id==='obstacle:Knock'));
assert.ok(s.manifest().adapters.some(a=>a.id==='obstacle:Stone Shape'));
assert.ok(s.manifest().adapters.some(a=>a.id==='relocation:Teleport'));
assert.equal(r.rankEligible,false);assert.equal(r.assessment().scorable,false);
assert.ok(w.access().longBook.includes('Passwall') && !w.access().prepared.includes('Passwall'));
assert.ok(w.access().prepared.includes('Teleport'));
const notInitiallyVisible=new Set(['relocation:Teleport','obstacle:Passwall','walk-passage','walk-road']);
assert.ok(initialView.every(v=>!v.observation.facts.length && v.attempts.every(d=>!notInitiallyVisible.has(d.adapterId))));
same(r,original);
function learnAndPrepare(route){
  route.act(W,action(route,'relocation:learn'));
  assert.ok(route.view(W).observation.facts.some(f=>f.kind==='sigil' && f.at===6));
  assert.ok(route.view('Cleric').observation.facts.every(f=>f.kind!=='sigil'));
  route.act(W,action(route,'rest-prepare'));
}
learnAndPrepare(r);
assert.equal(s.now,3606);
assert.ok(w.access().prepared.includes('Passwall') && !w.access().prepared.includes('Alarm'));
const recovery=r.party.rests.history().find(e=>e.type==='recovery-applied');
assert.equal(recovery.event.recoveryEvidence.method,'Actor.rest');assert.equal(recovery.event.at,3606);
same(r,original);
const cast=action(r,'obstacle:Passwall',W,d=>d.rank===5),pure=s.quotes(W,cast);
assert.equal(pure.length,1);assert.equal(pure[0].cost.spell,'Passwall');
assert.throws(()=>s.quotes(W,{...cast,grantId:'not-owned'}),/no observed compatible target or legal payment/);
assert.deepEqual(snap(r)[W].slots,initial[W].slots);
const opening=r.act(W,cast);
const [pass]=rows(r,'obstacle:Passwall','completion');
assert.equal(pass.actionId,opening);assert.equal(pass.payment.paid,true);assert.equal(pass.payment.cost.slotRank,5);
assert.deepEqual(pass.delivered,[]);assert.equal(s.position(W).at,'gallery');
assert.equal(w.actor.slots[4],initial[W].slots[4]-1);
assert.equal(w.io.snapshot().state.slotTurn,true);
assert.ok(r.barrier(cast.target).opening.through);
for(const m of r.party.actors){
  r.act(m.id,action(r,'walk-passage',m.id));
  assert.notEqual(s.position(m.id).at,court);
  r.act(m.id,action(r,'walk-passage',m.id,d=>d.to===court));
}
assert.equal(rows(r,'walk-passage','completion').length,8);
assert.equal(s.position(item).holder,null);
const entering=snap(r);same(r,original);
r.act(W,action(r,'engage'));
const steps=rows(r,'native-battle','native-step'),battle=steps.at(-1).result;
assert.deepEqual(steps[0].before[W].state,entering[W]);
assert.ok(battle.won && battle.killed===2 && battle.turns>0 && battle.turns<=3);
const turn=steps.find(e=>e.operation?.targetId==='cage-dial');
assert.equal(turn.operation.status,'deciphered');assert.equal(turn.boundary.kind,'turn');
assert.equal(turn.before[W].state.slotTurn,true);assert.equal(turn.after[W].state.slotTurn,false);
assert.ok(turn.at>=pass.at+6 && s.now>=turn.at+6);
const afterBattle=snap(r);
assert.ok(r.party.actors.some(m=>afterBattle[m.id].hp<entering[m.id].hp),'native enemy damage must survive');
assert.deepEqual(afterBattle[W].slots,entering[W].slots);
assert.deepEqual(afterBattle[W].prepared,entering[W].prepared);
assert.deepEqual(r.view(W).observation.facts[0],{destination:receiptSite,kind:'sigil',sigil:'relay-sequence',witness:'posted-sigil-sheet',
  sourceRef:'authored:sealed-dispatch#integration-v1/posted-sigils',at:6});
same(r,original);
r.act(W,action(r,'lift-dispatch'));assert.equal(s.position(item).holder,W);
assert.ok(r.view(W).attempts.some(d=>d.adapterId==='walk-road'));
const send=action(r,'relocation:Teleport',W,d=>d.objectId===item && d.rank===7);
const quote=s.quotes(W,send)[0];
assert.equal(quote.cost.slotRank,7);assert.equal(quote.cost.duration,6);
r.act(W,send);
const [teleported]=rows(r,'relocation:Teleport','completion');
assert.equal(teleported.information[0].outcome,'arrived');
assert.equal(teleported.information[0].familiarity,'Permanent circle');
assert.deepEqual(teleported.effects.find(e=>e.mode==='teleport').ids,[item]);
assert.equal(teleported.before[W].state.slots[4],afterBattle[W].slots[4]);
assert.deepEqual(teleported.before[W].state.prepared,afterBattle[W].prepared);
assert.equal(w.actor.slots[6],afterBattle[W].slots[6]-1);
assert.equal(s.position(W).at,court);assert.equal(s.position(item).at,receiptSite);assert.equal(s.position(item).holder,null);
assert.deepEqual(teleported.delivered,[]);assert.equal(s.outcome()[0].value,false);
assert.equal(s.position(receiver).at,'dispatch-office');
assert.ok(s.now<collectAt);
r.act(W,action(r,'wait-for-appointment'));
assert.equal(s.now,collectAt);assert.equal(s.position(item).holder,receiver);assert.equal(s.outcome()[0].value,true);
assert.deepEqual(rows(r,'receive-dispatch','world')[0].delivered,[item]);
assert.ok(rows(r,'receive-dispatch','world')[0].at>teleported.at);
assert.ok(r.party.actors.every(m=>m.actor.hp===afterBattle[m.id].hp));
assert.deepEqual(s.assessment().executionFaults,[]);same(r,original);

// RestHistory is evidence, not a preparation capability. Use the original
// RestAuthority completion object on the actual source Wizard, not a copy.
{
  const trial=openCombinedRoute(),m=trial.party.actors[0],rests=trial.party.rests;
  const d=action(trial,'rest-prepare');
  rests.begin(W,'short');trial.session.advanceTo(rests.nextBoundary(W));
  const {event}=rests.apply(rests.finish(W).recovery);
  const prepared=m.access().ordinaryPrepared.map(n=>n===d.drop?d.spell:n);
  const dto=structuredClone(rests.history().at(-1).event);
  assert.deepEqual(dto,event);
  assert.throws(()=>m.prepare(dto,prepared));
  assert.ok(!m.access().prepared.includes(d.spell));
  m.prepare(event,prepared);assert.ok(m.access().prepared.includes(d.spell));
}

// Private material, receiver behavior and emergency closure do not leak into
// public observation or candidate price before their actual time of discovery.
for(const variant of ['iron','absent','early-deadline']){
  const trial=openCombinedRoute({variant});assert.deepEqual(view(trial),initialView);
  learnAndPrepare(trial);
  if(variant==='early-deadline'){
    assert.equal(trial.session.now,3000);assert.ok(trial.session.audit().some(e=>e.type==='deadline'));
    assert.ok(!trial.party.rests.history().some(e=>e.type==='recovery-applied'));
    assert.ok(!trial.party.actors[0].access().prepared.includes('Passwall'));
    assert.equal(trial.session.outcome()[0].value,false);
    assert.throws(()=>trial.act(W,cast),/deadline/);continue;
  }
  assert.deepEqual(trial.session.quotes(W,action(trial,'obstacle:Passwall',W,d=>d.rank===5)),pure);
  if(variant==='iron'){
    assert.throws(()=>trial.session.start(pure[0]),/quote|ticket/); // Session-local even with identical prices
    trial.act(W,cast);
    const [failed]=rows(trial,'obstacle:Passwall','failure');
    assert.equal(failed.payment.paid,true);assert.equal(failed.modelError,false);
    assert.equal(trial.party.actors[0].actor.slots[4],initial[W].slots[4]-1);
    assert.equal(trial.view(W).attempts.some(d=>d.adapterId==='walk-passage'),false);
    assert.equal(trial.session.outcome()[0].value,false);
  }else assert.equal(rows(trial,'clerk-walk','world')[0].at,1806,'world runs while Wizard rests');
}
const ok=runCombinedRoute(),absent=runCombinedRoute({variant:'absent'}),iron=runCombinedRoute({variant:'iron'});
assert.equal(ok.received,true);assert.equal(absent.received,false);assert.equal(iron.received,false);
assert.deepEqual(ok.decisions,absent.decisions);
assert.equal(rows(absent.route,'relocation:Teleport','completion')[0].information[0].outcome,'arrived');
assert.equal(rows(absent.route,'receive-dispatch','world-failure').length,1);
assert.equal(absent.route.session.position(item).holder,null);
assert.equal(absent.route.session.position(item).at,receiptSite);
assert.deepEqual(absent.route.session.assessment().executionFaults,[]);
assert.ok(!iron.decisions.some(d=>d.key==='engage'));

// The unselected ordinary alternative is executable on the same map. It
// misses scheduled collection but can still hand-deliver before final close.
const foot=openCombinedRoute();
for(const step of ok.decisions){
  if(step.key==='send')break;
  foot.act(step.id,step.d);
}
const beforeFoot=snap(foot);
foot.act(W,action(foot,'walk-road'));
assert.equal(foot.session.position(W).at,receiptSite);
assert.equal(foot.session.position(item).holder,W);
assert.equal(foot.session.outcome()[0].value,false);
foot.act(W,action(foot,'give-dispatch'));
assert.equal(foot.session.outcome()[0].value,true);
assert.equal(rows(foot,'relocation:Teleport','payment').length,0);
assert.deepEqual(snap(foot)[W].slots,beforeFoot[W].slots);
assert.deepEqual(foot.session.assessment().executionFaults,[]);
console.log('Verified one shared Session/Day/Actor roster: learned sigil, short-rest swap, Passwall, movement, native battle, custody, individual object Teleport, and later receipt.');
