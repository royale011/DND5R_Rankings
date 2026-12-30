// Same paid prefix as the read-only audit. No reconstructed patient or reset clock.
import assert from 'node:assert/strict';
import test from 'node:test';
import {pathToFileURL} from 'node:url';
const load=n=>import(pathToFileURL(`${process.argv[2]}/adventure/${n}.mjs`));
const {openPlague}=await load('plague'),{reachPlagueBase}=await load('plague_policy');
const C='Cleric',target='patient-a',options={seed:1,medicalDemand:'patients',medicineDoses:0};
const gr='Greater Restoration',lr='Lesser Restoration';
function ward(mode){
  const h=openPlague({...options,actionTiming:mode});reachPlagueBase(h);
  const jobs=h.party.actors.map(m=>h.start(m.id,{adapterId:'plague:travel',to:'clinic',pace:'normal'}));
  h.session.advanceTo(Math.max(...jobs.map(j=>j.due)));
  for(const to of ['clinic-mid','ward']){h.act(C,{adapterId:'plague:walk',to});h.settle(C);}
  assert.equal(h.session.now,47412);assert.equal(h.ownTurn(C).id,'own-turn-3');return h;
}
const step=(h,point)=>h.act(C,{adapterId:'plague:step',point});
const cast=(h,spell,payment={})=>({adapterId:'plague:cast',...h.claim(C,spell,payment),target,mode:spell===gr?'exhaustion':'plague'});
const clean=h=>{assert.deepEqual(h.report().executionGaps,[]);assert.deepEqual(h.session.assessment().executionFaults,[]);};
if(process.argv[3]==='--meals'){
  const W='Wizard',meal=(foodId,waterIds)=>({adapterId:'plague:meal',foodId,waterIds});
  const waters=id=>[1,2].map(n=>`water:${id}:${n}`);
  const amounts=(h,d)=>[d.foodId,...d.waterIds].map(id=>h.inventory.inspect(id).contents.amount);
  const trace=(h,id)=>h.session.audit().filter(e=>e.actionId===id);
  const base=()=>{const h=openPlague({...options,contaminatedFood:true});reachPlagueBase(h);step(h,[0,0]);return h;};
  const move=point=>({adapterId:'plague:step',point});
  const stopped=(h,id,at,elapsed)=>{
    const e=trace(h,id).at(-1);assert.deepEqual([e.type,e.at,e.elapsed,e.error],['interruption',at,elapsed,null]);
    const gaps=h.report().executionGaps.filter(g=>g.actionId===id);assert.equal(gaps.length,1);
    assert.equal(gaps[0].elapsed,elapsed);assert.match(gaps[0].reason,/unresolved partial consumption/);
  };
  test('first unreachable second ends the reserved dinner; returning cannot resume it or shorten a fresh dinner',()=>{
    const h=base(),s=h.session,d=meal('food:Wizard',waters(C)),fresh=meal('food:Cleric',waters(W));
    const before=h.publicView(C).ownMeal,[stale]=s.quotes(C,d),id=s.start(s.quotes(C,d)[0]);
    assert.equal(s.now,45001);assert.deepEqual(h.position(d.foodId).point,[-5,0]);
    const walk=h.start(W,move([-20,0]));s.advanceTo(45002);
    assert.deepEqual(h.position(d.foodId).point,[-10,0]);assert.equal(h.inventory.inspect(d.foodId).holder,W);stopped(h,id,45002,1);
    s.advanceTo(walk.due);assert.equal(s.now,45004);s.advanceTo(46197);
    assert.equal(h.act(W,move([-5,0])).status,'completion');assert.equal(s.now,46200);
    assert.throws(()=>s.start(stale),/stale/);assert.throws(()=>h.start(C,d),/insufficient reachable meal/);
    const retry=h.start(C,fresh);assert.notEqual(retry.actionId,id);assert.equal(retry.due,47400);
    for(const at of [46201,retry.due-1]){
      s.advanceTo(at);stopped(h,id,45002,1);assert.deepEqual(h.publicView(C).ownMeal,before);
      assert.deepEqual(amounts(h,d),[480,4,4]);assert.deepEqual(amounts(h,fresh),[480,4,4]);
      for(const item of [d.foodId,...d.waterIds])assert.equal(h.inventory.inspect(item).contents.reservedBy,id);
      assert.equal(h.disease.actual(C).infection,null);
    }
    s.advanceTo(retry.due);assert.equal(trace(h,retry.actionId).at(-1).type,'completion');
    assert.deepEqual(amounts(h,fresh),[464,0,0]);assert.deepEqual(amounts(h,d),[480,4,4]);
    const n=h.publicView(C).ownMeal;assert.deepEqual([n.food-before.food,n.water-before.water],[1,8]);
    assert.deepEqual(h.records.filter(e=>e.kind==='ingested-infected-food').map(e=>[e.actionId,e.itemId,e.at]),[[retry.actionId,fresh.foodId,47400]]);
    assert.deepEqual(h.disease.history().filter(e=>e.kind==='exposure-save'&&e.subject===C&&e.origin.startsWith('food:')).map(e=>e.at),[47400]);
    assert.deepEqual(s.assessment().executionFaults,[]);
  });
  test('a real carrier path wholly within reach permits uninterrupted eating from that same pack',()=>{
    const h=base(),s=h.session,d=meal('food:Wizard',waters(C)),job=h.start(C,d),walk=h.start(W,move([0,5]));
    s.advanceTo(walk.due-1);assert.deepEqual(h.position(d.foodId).point,[-2.5,2.5]);
    s.advanceTo(walk.due);assert.deepEqual(h.position(d.foodId).point,[0,5]);assert.equal(h.inventory.inspect(d.foodId).holder,W);
    s.advanceTo(job.due-1);assert.deepEqual(amounts(h,d),[480,4,4]);s.advanceTo(job.due);
    assert.deepEqual(amounts(h,d),[464,0,0]);assert.equal(trace(h,job.actionId).at(-1).type,'completion');clean(h);
  });
  test('a single reserved waterskin on a departing road interrupts even with no local contact ticks',()=>{
    const h=base(),s=h.session,d=meal('food:Cleric',['water:Cleric:1','water:Wizard:2']),job=h.start(C,d);
    h.start(W,{adapterId:'plague:travel',to:'archive',pace:'normal'});s.advanceTo(job.due);
    stopped(h,job.actionId,45002,1);assert.deepEqual(amounts(h,d),[480,4,4]);assert.deepEqual(s.assessment().executionFaults,[]);
  });
  test('an injured eater cannot complete after losing consciousness',()=>{
    const h=base(),s=h.session,d=meal('food:Cleric',waters(C)),job=h.start(C,d),a=h.body(C);
    s.advanceTo(job.due-10);a.hit(a.hp,h.dice);assert.equal(a.hp,0);s.advanceTo(job.due);
    stopped(h,job.actionId,job.due-10,1190);assert.deepEqual(amounts(h,d),[480,4,4]);assert.deepEqual(s.assessment().executionFaults,[]);
  });
  test('NPC timer cannot consume its interrupted care portion after the carrier returns',()=>{
    const h=base(),s=h.session,npc='clinic-intake',d=meal('care-food:'+npc,['care-water:'+npc]);
    h.act(W,{adapterId:'plague:travel',to:'clinic',pace:'normal'});h.act(W,{adapterId:'inventory:take',itemId:d.foodId});
    assert.equal(h.inventory.inspect(d.foodId).holder,W);s.advanceTo(57600);
    const reserve=h.inventory.inspect(d.foodId).contents.reservedBy;assert(reserve);
    h.act(W,move([10540,0]));h.act(W,move([10555,0]));s.advanceTo(58800);
    assert.deepEqual(amounts(h,d),[32,16]);assert.equal(h.inventory.inspect(d.foodId).contents.reservedBy,reserve);
    const gaps=h.report().executionGaps;assert.deepEqual(gaps.map(g=>[g.actionId,g.at,g.elapsed]),[[reserve,57601,1]]);
    assert(!h.records.some(e=>e.kind==='actual-meal'&&e.actorId===npc));assert.deepEqual(s.assessment().executionFaults,[]);
  });
} else if(process.argv[3]!=='--v2'){
for(const [spell,moved] of [[gr,false],[gr,true],[lr,true]])test(`${spell}, movement first: ${moved}`,()=>{
  const h=ward(),s=h.session,a=h.body(C),m=h.party.actors.find(x=>x.id===C),rank=spell===gr?5:2;
  const d=cast(h,spell,{rank}),turn=s.currentTurn(C),[old]=s.quotes(C,d),slots=a.slots.slice();
  assert(s.ownsActorIO(C,m.io));assert.equal(a,m.actor);
  if(moved){step(h,[10565,40]);assert.throws(()=>s.start(old),/stale/);}
  const at=moved?47414:47412;assert.equal(s.now,at);assert.equal(s.currentTurn(C),turn);
  assert.equal(Math.hypot(...h.position(C).point.map((x,i)=>x-h.position(target).point[i])),5);
  const [q]=s.quotes(C,d);assert.deepEqual(q.cost,old.cost);
  assert.deepEqual([q.cost.duration,q.duration,q.occupancy,q.channel],[6,0,0,spell===gr?'main':'bonus']);
  assert.throws(()=>s.start(JSON.parse(JSON.stringify(q))),/unknown/);
  const job=s.start(q);assert.throws(()=>s.start(q));s.advanceTo(at);
  slots[rank-1]--;assert.deepEqual(a.slots,slots);assert(a.slotTurn);assert.equal(a.bonus,spell===gr);
  assert.equal(h.inventory.inspect('diamond-dust').quantity,spell===gr?3:4);
  const trace=s.audit().filter(e=>e.actionId===job);
  assert.deepEqual(trace.filter(e=>e.type==='payment').map(e=>[e.accepted,e.at,e.channel,e.payment.cost.duration]),[[true,at,q.channel,6]]);
  assert.equal(trace.at(-1).type,'completion');assert.equal(trace.at(-1).at,at);
  assert.equal(h.body(target).hp,2);assert.equal(h.body(target).exhaust,spell===gr?0:1);
  assert.equal(!!h.disease.actual(target).infection,spell===gr);
  assert.throws(()=>h.start(C,cast(h,spell===gr?lr:gr)),/payment/);assert.deepEqual(a.slots,slots);
  if(spell===gr){ // A second main cannot use DI even though its own payment is available.
    const di=cast(h,gr,{route:'intervention'});assert.equal(m.io.enumerate({actorId:C,claim:di},m.io.snapshot()).length,1);
    assert.deepEqual(s.quotes(C,di),[]);assert(a.di);
  }
  if(moved)assert.throws(()=>s.quotes(C,{adapterId:'plague:step',point:[10540,40]}),/movement/);
  step(h,moved?[10575,40]:[10565,40]);assert.equal(s.currentTurn(C),turn);
  assert(h.records.filter(e=>e.kind==='local-movement-paid').slice(moved?-2:-1).every(e=>e.turn===turn.id));clean(h);
});

for(const bonusFirst of [false,true])test(`DI uses effective main, not the printed bonus; bonus first: ${bonusFirst}`,()=>{
  const h=ward(),s=h.session,a=h.body(C),turn=s.currentTurn(C),slots=a.slots.slice();step(h,[10565,40]);
  const di=cast(h,lr,{route:'intervention'}),slot={...cast(h,lr,{rank:2}),target:'patient-b'};
  for(const d of bonusFirst?[slot,di]:[di,slot]){
    const [q]=s.quotes(C,d),intervene=d===di;
    assert.equal(q.duration,0);assert.equal(q.channel,intervene?'main':'bonus');
    assert.deepEqual(q.cost.cast.timing.base,{number:1,unit:intervene?'action':'bonus'});
    if(intervene)assert.equal(q.cost.cast.castingSourceRefs[0].pointer,'/classFeature/39');
    s.start(q);s.advanceTo(s.now);assert.equal(s.currentTurn(C),turn);
  }
  slots[1]--;assert.deepEqual(a.slots,slots);assert.equal(a.di,false);assert(a.slotTurn&&!a.bonus);
  assert.deepEqual(h.report().medicalCures.map(e=>[e.subject,e.at]),(bonusFirst?['patient-b',target]:[target,'patient-b']).map(id=>[id,47414]));clean(h);
});

test('point order is enforced even through raw start; an equal-clock ticket from another real world has no authority',()=>{
  const h=ward(),other=ward(),s=h.session,d=cast(h,gr),[q]=s.quotes(C,d);
  assert.throws(()=>other.session.start(q),/unknown/);assert.equal(other.inventory.inspect('diamond-dust').quantity,4);
  const [walk]=s.quotes(C,{adapterId:'plague:step',point:[10565,40]});s.start(q);
  assert.throws(()=>s.start(walk),/action point/);assert.equal(h.body(target).exhaust,1);
  s.advanceTo(s.now);assert.equal(h.body(target).exhaust,0);assert.throws(()=>s.start(walk),/stale/);
  step(h,[10565,40]);assert.equal(s.now,47414);clean(h);clean(other);
});

test('elapsed-work comparison reproduces the moved GR rejection, wait, payment and effect',()=>{
  const h=ward('elapsed-work'),s=h.session,slots=h.body(C).slots.slice(),d=cast(h,gr,{rank:5});
  assert.equal(s.quotes(C,d)[0].duration,6);step(h,[10565,40]);assert.deepEqual(s.quotes(C,d),[]);
  assert.throws(()=>h.start(C,d),/no currently executable/);assert.deepEqual(h.body(C).slots,slots);assert.equal(h.inventory.inspect('diamond-dust').quantity,4);
  h.settle(C);const r=h.start(C,d);assert.equal(s.currentTurn(C).id,'own-turn-4');assert.equal(r.due,47424);
  s.advanceTo(r.due);slots[4]--;assert.deepEqual(h.body(C).slots,slots);assert.equal(h.inventory.inspect('diamond-dust').quantity,3);
  assert.equal(h.body(target).exhaust,0);clean(h);
});

test('Mending keeps its minute price (effect unbound); the paid ritual really occupies all 606 seconds',()=>{
  const h=ward(),s=h.session,m=h.party.actors.find(m=>m.id===C),a=m.actor;
  const mend=h.claim(C,'Mending',{route:'cantrip'}),rit=h.claim(C,'Purify Food and Drink',{route:'ritual'});
  for(const [claim,seconds] of [[mend,60],[rit,606]]){
    const [q]=m.io.enumerate({actorId:C,claim},m.io.snapshot());
    assert.deepEqual([q.cost.duration,q.cost.channel,q.cost.cast.timing.requiresCastingConcentration],[seconds,'exclusive',true]);
  }
  assert.throws(()=>h.start(C,{adapterId:'plague:cast',...mend}),/no bound effect/);
  const start=s.now,slots=a.slots.slice(),r=h.start(C,{adapterId:'plague:cast',...rit,point:h.position(C).point});
  assert.equal(r.due,start+606);s.advanceTo(r.due-1);assert.equal(a.con.actionId,r.actionId);
  assert(!h.records.some(e=>e.kind==='food-purified'));assert.equal(s.currentTurn(C),null);
  s.advanceTo(r.due);assert.equal(a.con,null);assert.deepEqual(a.slots,slots);assert.equal(h.records.find(e=>e.kind==='food-purified').at,r.due);clean(h);
});
} else {
// Separate v2 contracts, same Cold as the original eight. No constructed IO or saved worlds.
const base=(opts={})=>{const h=openPlague({...options,contaminatedFood:true,...opts});reachPlagueBase(h);return h;};
const pfd=(h,route)=>({adapterId:'plague:cast',...h.claim(C,'Purify Food and Drink',{route}),point:h.position(C).point});
const contents=(h,id)=>h.inventory.inspect(id).contents;
const selfGR=h=>({...cast(h,gr,{rank:5}),target:C});
const events=(s,id)=>s.audit().filter(e=>e.actionId===id);
const member=h=>h.party.actors.find(m=>m.id===C);
for(const actionTiming of ['turn-point','elapsed-work'])test(`every concrete PFD price and grant, including DI: ${actionTiming}`,()=>{
  // Use each offered ticket in a fresh world; using the first would invalidate its siblings.
  for(const family of ['slot','intervention']){
    let paths;
    for(let i=0;!paths||i<paths.length;i++){
      const h=base({actionTiming}),s=h.session,m=member(h),a=m.actor;h.ownTurn(C);
      const d=pfd(h,family);delete d.route;
      const prices=m.io.enumerate({actorId:C,claim:d},m.io.snapshot());
      if(!paths)paths=prices.map(p=>p.path);
      assert.deepEqual(prices.map(p=>p.path),paths);
      assert.deepEqual([...new Set(prices.map(p=>p.cost.route))].sort(),family==='slot'?['ritual','slot']:['intervention']);
      const offers=s.quotes(C,d);assert.deepEqual(offers.map(({path,cost})=>({path,cost})),prices);
      assert.deepEqual(offers,s.quotes(C,{...d,route:null}));
      const q=offers[i],{route,rank}=q.cost,ritual=route==='ritual';
      assert.deepEqual([q],s.quotes(C,{...d,rank,route}));
      const duration=ritual?606:actionTiming==='turn-point'?0:6;
      assert.deepEqual([q.at,q.cost.duration,q.duration,q.occupancy,q.channel,q.attempt.grantId,q.attempt.route,q.attempt.rank],
        [45000,ritual?606:6,duration,duration,ritual?'exclusive':'main',d.grantId,route,rank]);
      const slots=[...a.slots],id=s.start(q);if(route==='slot')slots[rank-1]--;
      assert.equal(a.di,route!=='intervention');assert.equal(!!a.con,ritual);
      assert.deepEqual(events(s,id).filter(e=>e.type==='payment').map(e=>[e.accepted,e.payment.path,e.payment.cost]),[[true,q.path,q.cost]]);
      if(ritual){assert.equal(a.con.actionId,id);s.advanceTo(q.at+605);assert(contents(h,'food:Cleric').infected);}
      s.advanceTo(q.at+duration);assert.equal(events(s,id).at(-1).type,'completion');
      assert.equal(contents(h,'food:Cleric').purifiedAt,q.at+duration);assert(!a.con);assert.deepEqual(a.slots,slots);clean(h);
    }
  }
});

test('a spent main blocks raw start, even if the price, time and Actor version are still current',()=>{
  const h=base(),s=h.session,m=member(h),d=pfd(h,'ritual');assert.deepEqual(s.quotes(C,d),[]);h.ownTurn(C);
  const [q]=s.quotes(C,d),slots=[...m.actor.slots];
  // This shield operation takes main but does not change custody until it finishes.
  const [op]=s.quotes(C,{adapterId:'inventory:stow',itemId:'cleric-shield'});assert.equal(op.channel,'main');s.start(op);
  assert(s.interrupt(C,'stop before stowing','P2:controlled-interruption'));
  assert.equal(m.io.snapshot().version,q.version);assert.equal(s.now,q.at);assert.deepEqual(s.quotes(C,d),[]);
  assert.throws(()=>s.start(q),/action window/);assert.equal(h.records.filter(e=>e.kind==='spell-paid').length,0);
  assert(!m.actor.con);assert.deepEqual(m.actor.slots,slots);
  h.settle(C);h.ownTurn(C);const [next]=s.quotes(C,d);assert.equal(next.at,q.at+6);
  const r=h.act(C,selfGR(h));assert.equal(r.status,'completion');assert.deepEqual(s.quotes(C,d),[]);
  assert.throws(()=>s.start(next),/stale/);slots[4]--;assert.deepEqual(m.actor.slots,slots);
  assert.equal(h.inventory.inspect('diamond-dust').quantity,3);assert.equal(h.records.filter(e=>e.kind==='spell-paid').length,1);clean(h);
});

for(const interrupted of [false,true])test(`exclusive ritual across real scheduled turns, native damage interruption: ${interrupted}`,()=>{
  const h=base(),s=h.session,m=member(h),a=m.actor,d=pfd(h,'ritual'),slots=[...a.slots];
  assert.equal(a,h.body(C));assert(s.ownsActorIO(C,m.io));const first=h.ownTurn(C),owner=a.special.ownerTurns;
  const [q]=s.quotes(C,d),id=s.start(q),marker=a.con;assert.equal(marker.actionId,id);
  const road={adapterId:'plague:travel',to:'clinic',pace:'normal'};
  h.ownTurn('Wizard');assert.equal(s.currentTurn(C),first);
  for(const [i,at] of [q.at+6,q.at+12,q.at+604].entries()){
    s.advanceTo(at);assert.equal(s.currentTurn(C),null);assert.equal(a.special.ownerTurns,owner+i);
    const turn=h.ownTurn(C);assert.equal(turn.at,at);assert.equal(a.special.ownerTurns,owner+i+1);assert.equal(a.con,marker);
    assert.deepEqual(s.audit().filter(e=>e.type==='continued-magic'&&e.actionId===id).map(e=>e.at),[q.at+6,q.at+12,q.at+604].slice(0,i+1));
    const [walk]=s.quotes(C,road);assert.throws(()=>s.start(walk),/occupied/);
  }
  s.advanceTo(q.at+605);assert(contents(h,'food:Cleric').infected);assert.equal(a.con,marker);
  if(interrupted){
    // Controlled nonlethal damage, not a fabricated failed save or a new encounter.
    const hp=a.hp;assert(hp>60);a.hit(60,h.dice);assert.equal(a.hp,hp-60);assert(!a.con);
    s.advanceTo(s.now);assert.equal(events(s,id).at(-1).type,'interruption');assert.equal(events(s,id).at(-1).at,q.at+605);
  }
  s.advanceTo(q.at+606);assert(!a.con);assert.equal(contents(h,'food:Cleric').infected,interrupted);
  assert.equal(events(s,id).at(-1).type,interrupted?'interruption':'completion');assert.deepEqual(a.slots,slots);
  assert.equal(h.inventory.inspect('diamond-dust').quantity,4);assert.equal(events(s,id).filter(e=>e.type==='payment').length,1);
  // The exclusive reservation is gone, but this actual window's Magic is not refunded.
  assert.equal(s.currentTurn(C).at,q.at+604);assert.deepEqual(s.quotes(C,selfGR(h)),[]);assert.deepEqual(s.quotes(C,d),[]);
  h.settle(C);h.ownTurn(C);const retry=h.start(C,d);assert.equal(retry.due,s.now+606);s.advanceTo(retry.due);
  assert(!contents(h,'food:Cleric').infected);assert.equal(events(s,retry.actionId).at(-1).type,'completion');clean(h);
});

test('meal: same apparent ration and water, real consumption before CM food exposure',()=>{
  let projection;
  for(const [contaminatedFood,purify] of [[false,false],[true,false],[true,true]]){
    const h=base({contaminatedFood}),s=h.session,eater='Wizard',foodId='food:Wizard',waterIds=['water:Wizard:1','water:Wizard:2'];
    const d={adapterId:'plague:meal',foodId,waterIds},v=h.publicView(eater),a=h.body(eater);
    if(projection)assert.deepEqual(v,projection);projection=v;
    const pack=()=>h.inventory.inspect(foodId),amounts=()=>[pack().contents.amount,...waterIds.map(id=>contents(h,id).amount)];
    const n=amounts(),meal=v.ownMeal;a.hit(1,h.dice);const hp=a.hp;assert(hp<a.p.hp);
    const disease0=h.disease.history(),[q]=s.quotes(eater,d);assert.equal(q.duration,1200);
    assert.equal(pack().contents.infected,contaminatedFood);assert.equal(h.stock.nutrition(pack())>0,!contaminatedFood);
    const id=s.start(q);assert.equal(pack().contents.reservedBy,id);assert.deepEqual(amounts(),n);
    if(purify){const r=h.act(C,{...pfd(h,'slot'),point:h.position(eater).point});assert.equal(r.status,'completion');assert.equal(pack().contents.infected,false);}
    s.advanceTo(q.at+1199);assert.deepEqual(h.disease.history(),disease0);assert.deepEqual(h.publicView(eater).ownMeal,meal);
    assert.deepEqual(amounts(),n);s.advanceTo(q.at+1200);assert.equal(events(s,id).at(-1).type,'completion');
    assert.deepEqual(amounts(),[n[0]-16,0,0]);assert.equal(pack().contents.reservedBy,null);assert.equal(a.hp,hp);
    const after=h.publicView(eater).ownMeal;assert.deepEqual([after.food,after.water],[meal.food+1,meal.water+8]);
    const ingested=h.records.filter(e=>e.kind==='ingested-infected-food'&&e.actionId===id);
    const saves=h.disease.history().filter(e=>e.kind==='exposure-save'&&e.subject===eater&&e.origin==='food:'+foodId);
    if(contaminatedFood&&!purify){assert.equal(ingested.length,1);assert.equal(ingested[0].itemId,foodId);
      assert.deepEqual(saves.map(e=>[e.at,e.roll.dc]),[[46200,20]]);assert.deepEqual(ingested[0].result.roll,saves[0].roll);
      assert.equal(!!h.disease.actual(eater).infection,!saves[0].roll.success);
    }else{assert.deepEqual(ingested,[]);assert.deepEqual(saves,[]);assert.equal(h.disease.actual(eater).infection,null);}
    clean(h);
  }
});
}
