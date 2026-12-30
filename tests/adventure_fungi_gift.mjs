import assert from 'node:assert/strict';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {test} from 'node:test';

const {openFungi,playFungi,times}=await import(pathToFileURL(join(process.argv[2],'adventure/fungi.mjs')));
const H=3600,dawn=times['first-dawn'],midnight=times['supply-window'];
const wiz='wizard';
const audit=t=>t.session.audit();
const events=(t,id,type='world')=>audit(t).filter(e=>e.adapterId===id&&e.type===type);
const view=(t,id=wiz)=>t.player.view(id);
const attempt=(t,id,adapterId,match=()=>true)=>view(t,id).attempts.find(d=>d.adapterId===adapterId&&match(d));
const walkTo=(t,id,to)=>attempt(t,id,'walk',d=>d.to===to);
const receive=(t,id=wiz)=>attempt(t,id,'receive-morel');
const position=(t,id)=>t.session.position(id).at;
const offer=Object.freeze({adapterId:'receive-morel'});
const custody=(t,holder)=>assert.equal(t.session.position('supplies').holder,holder);
function walk(t,to,ids=t.player.ids){
  const p=t.player;
  const durations=ids.map(id=>p.start(id,walkTo(t,id,to)));
  p.wait(p.now()+Math.max(...durations));
  for(const id of ids)assert.equal(position(t,id),to);
}
function startB6(t){walk(t,'b6');assert(t.player.enterB6());}
function tickBattle(t,stop=()=>false){
  const p=t.player;
  while(p.inCombat()&&!stop())p.wait(p.now()+1);
  assert.deepEqual(t.result().coverage.executionFaults,[]);
}
function cleared(options={}){
  const t=openFungi({level:2,seed:10,gift:'deferred',...options});
  startB6(t);tickBattle(t);
  const workers=t.player.ids.filter(id=>position(t,id)==='vent');
  if(workers.length)walk(t,'b6',workers);
  walk(t,'threshold');
  return t;
}
function completeGift(t,id=wiz){
  const p=t.player,at=p.now();
  assert.deepEqual(receive(t,id),offer);
  const duration=p.start(id,offer);
  custody(t,'Sinensa');
  p.wait(at+duration);
  custody(t,id);
  assert(view(t,id).observation.visible.hands.includes('supplies'));
  assert.equal(t.result().giftAt,p.now());
  assert.equal(t.result().giftStatus,'received');
  const [handoff,...extras]=events(t,'receive-morel','completion');
  assert.deepEqual(handoff.effects,[{kind:'custody',entityId:'supplies',fromHolder:'Sinensa',toHolder:id,at:'b5'}]);
  assert.equal(handoff.sourceRef,'project:1B-deferred-morel-offer');
  assert.deepEqual(extras,[]);
  assert.equal(receive(t,id),undefined);
  assert.deepEqual(t.result().sameDay,{window:midnight,received:false,missed:true,missedAt:midnight});
  assert.deepEqual(t.result().coverage.executionFaults,[]);
}

test('project work pays two real mains; the first leaves fumes and hatch unchanged',()=>{
  const t=openFungi({level:2,seed:10,blockage:'project'});
  const work=()=>audit(t).filter(e=>e.detail?.action==='Work Vent Blockage');
  startB6(t);tickBattle(t,()=>work().length>0);
  const [one]=work();
  assert.equal(work().length,1);
  assert.equal(t.result().openedAt,null);
  assert.deepEqual(one.effects,[{kind:'observed',subject:'vent',field:'work',value:'first-action'}]);
  assert.equal(one.after['fire-snake'].state.active,false);
  assert.equal(view(t,one.actorId).observation.visible.b6.light,'smoky-orange');
  assert.equal(view(t,one.actorId).observation.visible.b6.crystal,'intact');
  tickBattle(t);
  const [,two,...extras]=work();
  assert.deepEqual(extras,[]);
  assert(two);
  assert.notEqual(two.nativeStep,one.nativeStep);
  for(const [i,e] of [one,two].entries()){
    assert.deepEqual(e.payment.cost,{main:1});
    assert.equal(e.payment.timing,'native-own-turn');
    assert.equal(e.payment.path,'project:1B-two-action-blockage');
    assert(e.detail.reach<=5+1e-8);
    // A draw on the same turn need not appear in the turn's initial snapshot.
    assert(e.after[e.actorId].state.inventory.held.includes(e.detail.tool));
    const decision=audit(t).find(d=>d.nativeStep===e.nativeStep&&d.detail?.decision?.kind==='whack');
    assert(decision.detail.observation.hands.includes(e.detail.tool));
    assert.equal(decision.detail.observation.vent.work.done,i);
    assert.deepEqual(e.detail.work,{done:i+1,required:2});
  }
  assert.equal(t.result().openedAt,two.at);
  assert(two.effects.some(e=>e.subject==='cave'&&e.field==='air'&&e.value==='clear'));
  assert.equal(two.after['fire-snake'].state.active,true);
  assert.match(two.detail.clearanceEffectsRef,/adventure-dosi\.json#.*\/7\/entries\/4$/);
  assert(!audit(t).some(e=>e.detail?.action==='Shatter Fire Crystal'));

  const book=openFungi({level:2,seed:10});startB6(book);tickBattle(book);
  const strikes=audit(book).filter(e=>e.detail?.action==='Shatter Fire Crystal');
  assert.equal(strikes.length,1);
  assert.equal(strikes[0].payment.path,two.detail.clearanceEffectsRef);
  assert.equal(book.result().openedAt,strikes[0].at);
});

test('receiver completing travel exactly at dawn is absent at waking, then accepts once at B5',()=>{
  const t=cleared(),p=t.player,walk=walkTo(t,wiz,'b5');
  const [quote]=t.session.quotes(wiz,walk);
  p.wait(dawn-quote.duration);
  assert.equal(receive(t),undefined);
  assert.equal(p.start(wiz,walk),quote.duration);
  p.wait(dawn-1);assert.equal(position(t,wiz),'threshold');custody(t,'Sinensa');
  p.wait(dawn);assert.equal(position(t,wiz),'b5');custody(t,'Sinensa');
  const [wakes]=events(t,'sinensa-wakes');
  assert.deepEqual(wakes.information[0].present,[]);
  assert.equal(wakes.information[0].receiver,null);
  assert.equal(t.result().giftStatus,'offer-pending');
  assert(!Object.hasOwn(view(t,'cleric').observation.visible,'morelOffer'));
  assert.throws(()=>p.start('cleric',offer),/not an observed/);
  completeGift(t);
});

test('B5 sleeper does not receive or recover at dawn; a real completed period permits later receipt',()=>{
  const t=cleared(),p=t.player;
  walk(t,'b5',[wiz]);
  p.wait(dawn-2*H);
  p.restStart(wiz,'long');
  const before=view(t).observation.own.state;
  p.wait(dawn);
  assert.deepEqual(events(t,'sinensa-wakes')[0].information[0].present,[wiz]);
  assert.deepEqual(t.result().overnight[0].inProgress,[wiz]);
  assert.deepEqual(t.result().overnight[0].recovered,[]);
  assert.equal(t.party.rests.state(wiz).active.activity,'sleep');
  assert.equal(receive(t),undefined);
  assert.throws(()=>p.start(wiz,offer),/not an observed/);
  custody(t,'Sinensa');
  assert.equal(p.restFinish(wiz).status,'unfinished');
  assert.deepEqual(view(t).observation.own.state.slots,before.slots);
  assert.equal(view(t).observation.own.state.hp,before.hp);
  p.wait(dawn+6*H);
  const recovery=p.restFinish(wiz);
  assert.equal(recovery.status,'applied');
  assert.equal(recovery.event.kind,'long-rest');
  assert.equal(view(t).observation.own.state.hp,view(t).observation.own.state.maxHp);
  assert.deepEqual(t.result().overnight[0].recovered,[],'dawn does not retrospectively record later recovery');
  custody(t,'Sinensa');
  completeGift(t);
});

test('in-rest handoff stays an open question, without claiming an interruption or dropping the offer',()=>{
  const t=cleared(),p=t.player,rests=t.party.rests;
  walk(t,'b5',[wiz]);
  p.wait(dawn-7*H);p.restStart(wiz,'long');
  p.wait(dawn-H);rests.activity(wiz,'light');
  p.wait(dawn);
  assert.equal(t.result().giftStatus,'offer-pending');
  assert(t.result().coverage.material.some(g=>/active light rest/.test(g.reason)));
  assert.equal(receive(t),undefined);
  custody(t,'Sinensa');
  assert.equal(p.restFinish(wiz).status,'unfinished');
  p.wait(dawn+H);
  assert.equal(p.restFinish(wiz).status,'applied');
  assert(!rests.history().some(e=>e.type==='interrupted'));
  assert(!t.result().coverage.material.some(g=>/active light rest/.test(g.reason)));
  completeGift(t);
});

test('a departing PC at dawn is not a free recipient; returning clears actual interference',()=>{
  const t=cleared(),p=t.player;
  walk(t,'b5',[wiz]);
  p.wait(dawn-1);
  const leaving=p.start(wiz,walkTo(t,wiz,'threshold'));
  assert(leaving>1);
  p.wait(dawn);
  const [wakes]=events(t,'sinensa-wakes');
  assert.deepEqual(wakes.information[0].present,[wiz]);
  assert.equal(wakes.information[0].receiver,null);
  assert.equal(receive(t),undefined);
  custody(t,'Sinensa');
  p.wait(dawn-1+leaving);
  assert.equal(position(t,wiz),'threshold');
  walk(t,'b5',[wiz]);
  completeGift(t);
});

test('the first of two concurrent eligible receivers commits the only gift',()=>{
  const t=cleared(),p=t.player,other='cleric';
  p.wait(dawn);walk(t,'b5',[wiz,other]);
  assert.deepEqual(receive(t,other),offer);
  const time=p.now(),a=p.start(wiz,offer),b=p.start(other,offer);
  p.wait(time+Math.max(a,b));
  assert.deepEqual(events(t,'receive-morel','completion').map(e=>e.actorId),[wiz]);
  const [failure]=events(t,'receive-morel','failure');
  assert.equal(failure.actorId,other);
  assert.match(failure.reason,/no live morel offer/);
  custody(t,wiz);
  assert.deepEqual(t.result().coverage.executionFaults,[]);
});

test('no lawful long-rest site does not invent recovery; both routes check the tide at dawn',()=>{
  const rested=openFungi({level:2,seed:10,gift:'deferred'});
  const denied=openFungi({level:2,seed:10,gift:'deferred',longRest:'unavailable'});
  assert.throws(()=>denied.player.restStart('rogue','long'),/no lawful long-rest opportunity/);
  assert.throws(()=>denied.party.rests.begin(wiz,'long'),/no lawful long-rest opportunity/);
  assert(view(denied,'rogue').observation.visible.hands.includes('Rapier'),'refusal does not stow gear');
  for(const [t,canRest] of [[rested,true],[denied,false]]){
    const r=playFungi(t,{attend:'late'});
    assert.equal(r.morel.holder,'Tarak');
    assert(r.tarakAt>r.giftAt&&r.giftAt>dawn);
    assert.equal(r.sameDay.missedAt,midnight);
    const [check]=r.overnight;
    assert.equal(check.at,dawn);
    assert.equal(check.footLane,'flooded');
    const observed=events(t,'overnight-check')[0];
    assert.deepEqual(observed.effects,[{kind:'observed',subject:'B1',field:'foot-lane',value:'flooded'}]);
    const actual=t.party.rests.history().filter(e=>e.type==='recovery-applied');
    assert.equal(actual.length,canRest?4:0);
    assert.deepEqual(check.recovered.map(e=>e.restId),actual.map(e=>e.event.id));
    assert.equal(view(t).observation.own.state.slots[0]>0,canRest);
    assert.deepEqual(r.coverage.executionFaults,[]);
    assert.equal(r.coverage.rankEligible,false);
  }
});

test('1B: the witnessed waking gift pays before return; midnight is pressure only',()=>{
  const t=cleared({gift:'book',observeUntil:dawn+60});
  const p=t.player;
  walk(t,'b5');p.wait(midnight);
  assert.equal(t.result().goals.supplies.value,null);
  assert.equal(t.result().goals.midnight.points,0);
  p.wait(dawn);
  const live=t.result();
  assert.equal(live.goals.supplies.points,32.5);
  assert.equal(live.goals.receipt.at,dawn);
  assert.equal(live.tarakAt,null);
  assert.equal(live.goals.onward.elapsed,0);
  assert.equal(live.goals.onward.deliveredBy,null);
  assert.equal(live.goals.assessment,null);
  p.wait(dawn+60);
  const done=t.result().goals;
  assert.equal(done.assessment.value,1,JSON.stringify(done.assessment));
  assert.equal(done.pressure.value,.675);
  assert.equal(done.assessment.parts[2].witness,done.receipt.witness);
  assert.equal(done.assessment.ranking_eligible,false);
});
test('1B: real handover to Tarak does not earn the gift twice or erase it',()=>{
  const end=36*H;
  const t=openFungi({level:2,seed:10,observeUntil:end});
  const r=playFungi(t);
  assert.ok(r.giftAt<r.tarakAt&&r.tarakAt<end);
  custody(t,'Tarak');
  assert.equal(r.goals.supplies.points,32.5);
  assert.equal(r.goals.onward.elapsed,r.tarakAt-r.giftAt);
  t.player.wait(end);
  const g=t.result().goals;
  assert.equal(g.assessment.value,1);
  assert.equal(g.pressure.value,.675);
  assert.deepEqual(g.receipt,r.goals.receipt);
  assert.deepEqual(g.onward,r.goals.onward);
  assert.ok(g.onward.deliveredBy&&g.onward.walks>0);
});
test('1B: waking alone, an unaccepted offer and a gap do not prove receipt',()=>{
  assert.throws(()=>openFungi({observeUntil:dawn}),/observation/);
  for(const gift of ['book','deferred']){
    const t=cleared({gift,observeUntil:dawn+60});
    t.player.wait(dawn+60);
    const g=t.result().goals;
    assert.equal(g.receipt,null);
    assert.equal(g.supplies.points,0);
    assert.equal(g.assessment.value,.675);
    assert.equal(g.pressure.value,.675);
    custody(t,'Sinensa');
  }
  const t=openFungi({level:2,seed:10,observeUntil:dawn+60});
  t.player.wait(dawn+60);
  assert.equal(t.result().goals.assessment.value,null);
  assert.equal(t.result().goals.supplies.value,null);
});

test('1B: a spell on the way out costs a real slot without changing the receipt',()=>{
  const t=cleared({gift:'book'});
  const p=t.player;
  walk(t,'b5');
  p.restStart(wiz,'long');
  p.wait(p.now()+8*H);
  p.restFinish(wiz);
  p.wait(dawn);
  const before=t.result().goals;
  assert.equal(before.supplies.points,32.5);
  assert.equal(before.onward.slotsSpent,0);
  const armor=attempt(t,wiz,'self-mage-armor');
  assert.ok(armor);
  const duration=p.start(wiz,armor);
  p.wait(p.now()+duration);
  const after=t.result().goals;
  assert.equal(after.onward.slotsSpent,1);
  assert.equal(after.onward.payments,1);
  assert.deepEqual(after.receipt,before.receipt);
  assert.equal(after.supplies.points,32.5);
  assert.equal(after.onward.tarakAt,null);
  assert.deepEqual(t.result().coverage.executionFaults,[]);
});
