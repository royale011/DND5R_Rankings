// Correct-state regressions on the addressed F2 lane, not scores or a replay of the v1 defect assertions.
import assert from 'node:assert/strict';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
const root=resolve(process.argv[2]),load=n=>import(pathToFileURL(join(root,'adventure',n+'.mjs')));
const {binding,openIcecrown}=await load('icecrown');
const {D,L,ids,real,dream}=await load('icecrown_geometry');
const {createCastingInventory}=await load('casting_inventory'),{openPartyBattle}=await load('party_battle');
const fresh=(p={})=>openIcecrown({seed:36,rounds:1,...p});
const steps=h=>h.session.audit().filter(e=>e.type==='native-step');
const events=(h,k)=>h.frost.journal.filter(e=>e.kind===k);
function advance(h,to,expected=to){h.session.advanceTo(to);assert.deepEqual(h.session.assessment().executionFaults,[]);
  assert.equal(h.session.now,expected);assert.equal(h.party.clock(),expected);assert(Math.abs(h.day.hours*3600-expected)<1e-7);}
const counters=s=>s.events.filter(e=>e.kind==='counter'||e.kind==='counter-interrupted');
const usedSlot=s=>s.payments.filter(p=>p.family==='slot');
function ledger(h){let count=0;for(const s of steps(h)){const payments=usedSlot(s);
  assert(payments.every(p=>p.kind==='Actor.pay'&&ids.includes(p.actorId)));
  assert.equal(new Set(payments.map(p=>p.actorId)).size,payments.length); // per person per initiative turn
  for(const id of ids){const p=payments.find(p=>p.actorId===id);
    assert.deepEqual(s.after[id].state.slots,s.before[id].state.slots.map((v,i)=>v-Number(p?.rank===i+1)));}
  count+=payments.length;
}assert(count>0);}
function quote(m,spell,rank){const grant=m.sourceInventory.find(g=>g.resource===spell&&g.families.includes('slot'));assert(grant);
  const s=m.io.snapshot(),req={actorId:m.id,claim:{grantId:grant.grantId,spell,route:'slot',rank}};
  return {s,req,q:m.io.enumerate(req,s).find(q=>q.cost.rank===rank)};}
let checks=0;
function check(name,fn){fn();console.log('boundary',++checks,name);}

check('two real Chain Lightning uses against one stable Rogue',()=>{
  const h=fresh({seed:1,counters:false});advance(h,1);const rogue=h.day.party[3];
  Object.assign(rogue,{hp:0,stable:true,temp:0,failures:0});
  for(const [t,n] of [[2,1],[3,2]]){advance(h,t);assert.deepEqual([rogue.hp,rogue.stable,rogue.failures,rogue.dead],[0,false,n,false]);}
  const bolts=events(h,'pc-damage').filter(e=>e.id==='Rogue');assert.deepEqual(bolts.map(e=>e.owner),L);
  assert(bolts.every(e=>e.automatic&&e.passed===false&&e.amount===e.raw&&e.amount>0));assert.deepEqual(bolts.map(e=>e.raw),[47,41]);
  assert.deepEqual(events(h,'chain').map(e=>[e.id,e.targets[0]]),L.map(id=>[id,'Rogue']));
  assert(h.frost.monsters.every(e=>e.chain===0));
});
check('0 HP, critical, massive and temp HP on the enrolled Actor.hit',()=>{
  // Controlled damage inputs to the actual Actor method, NOT extra enemy attacks.
  const h=fresh(),m=h.party.actors[3],a=m.actor,die=h.day.rd[3];assert.equal(a,h.day.party[3]);
  const state=()=>{const s=m.io.snapshot().state;return [s.hp,s.temp,s.stable,s.failures,s.dead];};
  Object.assign(a,{hp:0,stable:true,temp:5});a.hit(0,die);assert.deepEqual(state(),[0,5,true,0,false]);
  a.hit(3,die,false,true);assert.deepEqual(state(),[0,2,false,2,false]);
  a.hit(1,die);assert.deepEqual(state(),[0,1,false,3,true]);
  // At zero use damage taken; from positive HP use excess after temp and current HP.
  const w=h.day.party[0];w.hp=0;w.stable=true;w.temp=2;w.hit(w.p.hp,h.day.rd[0]);
  assert.deepEqual([w.dead,w.stable,w.temp],[true,false,0]);
  const cl=h.day.party[1];cl.hp=5;cl.temp=3;cl.hit(3+5+cl.p.hp-1,h.day.rd[1]);
  assert.deepEqual([cl.hp,cl.temp,cl.dead,cl.failures],[0,0,false,0]);
  const wl=h.day.party[2];wl.hp=5;wl.temp=3;wl.hit(3+5+wl.p.hp,die);assert(wl.dead);
});
check('45 feet, observer-specific sight, reaction and real slots on the western turn',()=>{
  const h=fresh(),w=h.party.actors[0],west=h.frost.monsters[0];west.invisible=true;
  assert.equal(h.frost.space.distance(w.id,west.id),45);assert(!h.frost.visible(w.id,west.id,60));
  assert(!h.session.view(w.id).observation.visible.visible.includes(west.id));advance(h,0);
  // Both liches act at t=0 in this seed. Inspect the western turn, not the end of the second.
  const s=steps(h)[0];assert.equal(s.boundary.actorId,west.id);assert.equal(s.after[west.id].state.chain,0);
  assert(s.events.some(e=>e.kind==='dragon-damage'));assert(!counters(s).some(e=>e.id===w.id));
  assert(!usedSlot(s).some(p=>p.actorId===w.id));assert(s.after.Wizard.state.reaction);
  assert.deepEqual(s.after.Wizard.state.slots,s.before.Wizard.state.slots);
  // Reverse the observer: a Lich has its own printed 120-foot Truesight; a normal Wizard does not.
  const yes=fresh(),wizard=yes.party.actors[0];wizard.actor.invisible=true;
  assert(yes.frost.visible(L[0],wizard.id,60));assert(!yes.frost.visible('Cleric',wizard.id,60));
  assert.equal(quote(wizard,'Counterspell',3).q,undefined);advance(yes,0);const first=steps(yes)[0];
  assert.deepEqual(first.before.Wizard.state.inventory.held,[]);assert(first.before.Wizard.state.inventory.freeHand);
  assert(counters(first).some(e=>e.id===L[0]&&e.caster===wizard.id&&e.distance===45));
  assert(counters(first).some(e=>e.id===wizard.id&&e.caster===L[0]));assert(!first.after.Wizard.state.reaction);
  assert(usedSlot(first).some(p=>p.actorId===wizard.id&&p.spell==='Counterspell'&&p.rank===3));ledger(yes);
});
check('S-only Counterspell refused with both physical hands occupied',()=>{
  // Same four starting pouches, not a second inventory or an override of read/allows.
  // In this controlled custody configuration Wizard is HOLDING two of them.
  const ref=binding.refs.f2.ref;let h;
  const stock=createCastingInventory({actors:ids.map(id=>({id,hands:2,wearingArmor:['Cleric','Rogue'].includes(id),canSpeak:true,sourceRef:ref})),
    items:ids.map(id=>({id:id+'-pouch',kind:'component-pouch',holder:id==='Rogue'?'Wizard':id,held:['Wizard','Rogue'].includes(id),sourceRef:ref})),
    clock:()=>h?.session.now??0,locate:id=>h?.session.position(id).at??real,withinReach:()=>false,accepts:()=>false});
  const members=binding.picks.map((pick,i)=>({id:ids[i],pick,zone:real,lastLongRestFinished:null,inventory:stock.forActor(ids[i])}));
  h=openPartyBattle({members,seed:36,f2:{rounds:1},scene:{zones:[real,dream].map(id=>({id,sourceRef:ref})),
    geometry:{sense:({actorId})=>({visible:h.frost.space.targets(actorId,60).filter(id=>h.frost.visible(actorId,id,60))})},
    verification:{sourceRef:ref,groups:{guards:L,patient:[D]}}}});
  stock.bindSession(h.session);assert(h.session.startNative({zone:real,npcOperationId:'4a-f2'}));
  const w=h.party.actors[0];assert.equal(w.actor,h.day.party[0]);assert(h.session.ownsActorIO(w.id,w.io));
  assert(w.actor.prepared.has('Counterspell'));assert(h.frost.visible(w.id,L[0],60));advance(h,0);
  const s=steps(h)[0],inv=s.before.Wizard.state.inventory;assert.equal(inv.freeHand,false);assert(inv.canSpeak);
  assert.deepEqual(inv.held.map(x=>x.id).sort(),['Rogue-pouch','Wizard-pouch']);assert.deepEqual(binding.monsterComponents.Counterspell,{s:true});
  assert.equal(s.boundary.actorId,L[0]);assert(s.events.some(e=>e.kind==='chain'));
  assert(!counters(s).some(e=>e.id===w.id));assert(!usedSlot(s).some(p=>p.actorId===w.id));assert(s.after.Wizard.state.reaction);
  assert.deepEqual(s.after.Wizard.state.slots,s.before.Wizard.state.slots);
});
check('each global turn has its own slot ledger; Shield/Counterspell share one reaction',()=>{
  const h=fresh({rounds:2}),w=h.party.actors[0],{req,q,s}=quote(w,'Mage Armor',1);assert(q);
  assert(w.io.commit(req,{...q,expectedVersion:s.version})); // actual isolated prior debit, no buff
  advance(h,11);ledger(h);const all=steps(h),first=all[0];assert(first.before.Wizard.state.slotTurn);
  assert(usedSlot(first).some(p=>p.actorId===w.id&&p.spell==='Counterspell'&&p.rank===3));
  const west=L[0],shield=all.find(s=>s.events.some(e=>e.kind==='Shield'&&e.active));assert(shield);
  assert.deepEqual(shield.boundary,{kind:'turn',actorId:west,round:2});assert(shield.events.some(e=>e.action==='Pounce'));
  assert.deepEqual(usedSlot(shield).map(p=>[p.actorId,p.rank]),[['Wizard',3],['Warlock',5]]);
  assert.deepEqual([shield.after[west].state.shield,shield.after[west].state.lr,shield.after[L[1]].state.lr],[true,2,4]);
  for(const turn of all)for(const id of L){let available=turn.boundary.actorId===id||turn.before[id].state.reaction;
    for(const e of turn.events.filter(e=>e.id===id&&['Shield','counter','counter-interrupted'].includes(e.kind))){assert(available);available=false;}
    assert.equal(turn.after[id].state.reaction,available);}
  const other=fresh({seed:3});advance(other,5);ledger(other);
  assert.deepEqual(steps(other).filter(s=>usedSlot(s).some(p=>p.actorId==='Warlock')).map(s=>[s.boundary.round,s.boundary.actorId]),[[1,west],[1,'Cleric']]);
});
function samePrefix(a,b){
  assert.deepEqual(a.frost.journal,b.frost.journal);assert.deepEqual([...a.frost.pending],[...b.frost.pending]);
  // Segment IDs, technical 'done' and unfinished notices can differ; no turn, state or payment can.
  const semantic=h=>steps(h).map(({at,boundary,before,after,payments,events})=>({at,boundary,before,after,payments,events}));
  assert.deepEqual(semantic(a),semantic(b));for(const id of ids)assert.deepEqual(a.session.position(id),b.session.position(id));
}
check('1+1+1 and 3 rounds: same cursor, declarations, payments, enemies and returns',()=>{
  for(const hostiles of ['boundary','printed']){
    const opts={seed:3,plan:'dream',counters:false,hostiles},a=fresh(opts),b=fresh({...opts,rounds:3});
    advance(a,17,5);advance(b,5);samePrefix(a,b);assert(a.frost.paused);assert.equal(a.frost.pending.size,2);
    assert.equal(steps(a).length,7);assert.equal(steps(a).at(-1).result.status,'unfinished');
    advance(a,17,5);assert.equal(steps(a).length,7);a.frost.resume(1);
    for(const t of [6,7,10,11]){advance(a,t);advance(b,t);samePrefix(a,b);}
    if(hostiles==='boundary'){
      assert(events(a,'Magic:enter').some(e=>e.id==='Wizard'&&e.at===7));
      const [word,cure]=events(a,'heal'),[back,back2]=events(a,'return');assert.deepEqual([word.at,word.spell,cure.at,cure.spell],[5,'Healing Word',11,'Cure Wounds']);
      assert.deepEqual(events(a,'return').map(e=>[e.at,e.id,e.combatLane]),[[10,'Warlock',true],[11,'Cleric',true]]);
      assert(a.frost.journal.indexOf(cure)<a.frost.journal.indexOf(events(a,'return')[1]));
    }else{assert.deepEqual(events(a,'Eldritch Burst').filter(e=>e.at===6).map(e=>e.id),[L[0],L[0],L[0],L[1],L[1],L[1]]);
      assert(a.frost.dragon.dead);assert.equal(events(a,'return').length,2);}
    a.frost.resume(1);advance(a,17);advance(b,17);samePrefix(a,b);assert.equal(steps(a).length,21);
    assert.equal(a.frost.pending.size,0);if(hostiles==='boundary')assert(events(a,'return').some(e=>e.id==='Wizard'&&e.at===13));
  }
});
check('the eight-round segment limit cannot strand an already scheduled return',()=>{
  const h=fresh({seed:3,rounds:8,plan:'dream',hostiles:'boundary',counters:false});h.day.party[1].special.incapacitated=true;
  advance(h,50,47);assert(h.frost.paused);assert.equal(h.frost.pending.get('Wizard')?.dueTurn,9);
  assert.throws(()=>h.frost.resume(9),/invalid F2 resume/);h.frost.resume(1);advance(h,49);
  assert(events(h,'return').some(e=>e.id==='Wizard'&&e.dueTurn===9&&e.at===49&&e.combatLane));assert.equal(h.session.position('Wizard').at,real);
});
check('true clear: able entrant still acts, pays, then returns at own turn end',()=>{
  const h=fresh({seed:1,plan:'dream',hostiles:'boundary',counters:false}),cl=h.party.actors[1].actor;
  advance(h,4);for(const e of h.frost.monsters)e.hp=0;advance(h,5);assert(!h.session.nativeActive&&!h.frost.paused);
  advance(h,9);const before=cl.slots[5];assert.equal(h.session.position('Cleric').at,dream);advance(h,10);
  const heal=events(h,'heal').find(e=>e.round===2&&e.id==='Cleric'),back=events(h,'return').find(e=>e.id==='Cleric');
  assert.deepEqual([heal.spell,heal.healed,back.at,back.combatLane],[ 'Cure Wounds',98,10,false]);
  assert(h.frost.journal.indexOf(heal)<h.frost.journal.indexOf(back));assert.equal(cl.slots[5],before-1);
  assert.equal(h.session.position('Cleric').at,real);assert.equal(h.frost.dragon.bonds,'unbound');
});

check('current observation is neither a cast ticket nor a reaction; Evasion remains separate',()=>{
  const h=fresh(),w=h.party.actors[0],west=L[0];assert(quote(w,'Mage Armor',1).q);
  const seesWest=id=>h.session.view(id).observation.visible.visible.includes(west);
  w.actor.incapacitated=true;assert(w.actor.hp>0&&seesWest(w.id));assert(!quote(w,'Mage Armor',1).q);
  w.actor.special.blinded=true;assert(!seesWest(w.id));delete w.actor.special.blinded;
  const dragon=h.frost.dragon;dragon.blinded=true;assert(h.frost.visible(D,west,15)); // printed Blindsight 30 ft.
  assert(!h.frost.visible(D,w.id,60));dragon.unconscious=true;assert(!h.frost.visible(D,west,15));
  delete dragon.blinded;delete dragon.unconscious;
  advance(h,0);const s=steps(h)[0];assert.equal(s.boundary.actorId,west);assert(s.events.some(e=>e.kind==='chain'));
  assert(!counters(s).some(e=>e.id===w.id));assert(!usedSlot(s).some(p=>p.actorId===w.id));assert(s.after.Wizard.state.reaction);

  for(const [condition,view,automatic,lost] of [[null,true,false,23],['incapacitated',true,false,47],['unconscious',false,true,47]]){
    const b=fresh({seed:1,counters:false});advance(b,1);const a=b.day.party[3],hp=a.hp;
    if(condition)a.special[condition]=true;assert(hp>0);assert.equal(b.session.view('Rogue').observation.visible.visible.includes(west),view);
    advance(b,2);const [hit]=events(b,'pc-damage').filter(e=>e.id==='Rogue');
    assert.deepEqual([hit.raw,hit.automatic,hit.passed,hp-a.hp],[47,automatic,false,lost]);
  }
});

check('actual Rend and Pounce dice, including distance, cancellation, misses and HP',()=>{
  // The GM supplies only current state. The die tap returns each real seeded draw unchanged.
  function attacks(condition,reach,edge,adjacentCrit,{proneDragon=false,gift=false}={}){
    const h=fresh({seed:1,hostiles:'boundary',counters:false}),{dragon,space,monsters:[target]}=h.frost;
    if(condition)target[condition]=true;
    if(reach===5)for(const x of [-3,-2])assert(space.move(target.id,x,11,5));
    assert.equal(space.distance(D,target.id),reach);dragon.hp=222;
    if(proneDragon)dragon.prone=true;if(gift)dragon.special.sccAdvUntil=60;
    const r=h.day.r,original=r.die,draws=[],hp=target.hp;
    r.die=function(sides){const value=original.call(this,sides);draws.push([sides,value]);return value;};
    try{advance(h,5);}finally{r.die=original;}
    let i=0;const take=sides=>{const [s,n]=draws[i++];assert.equal(s,sides);return n;};
    const rolls=events(h,'Rend');assert.deepEqual(rolls.map(e=>e.action),['Multiattack','Multiattack','Multiattack','Pounce','Pounce','Pounce']);
    for(const e of rolls){assert.equal(e.id,target.id);assert.equal(e.reach,reach);
      const first=take(20),face=edge===0?first:(edge>0?Math.max:Math.min)(first,take(20));assert.equal(e.face,face);
      const hit=face===20||(face!==1&&face+15>=target.m.ac);let damage=0;
      if(hit){damage=9;for(let n=face===20||adjacentCrit?10:5;n>0;n--)damage+=take(6);}
      assert.equal(e.damage,damage);
    }
    assert.equal(i,draws.length);assert.equal(hp-target.hp,rolls.reduce((n,e)=>n+e.damage,0));
    if(gift)assert.equal(dragon.special.sccAdvUntil,undefined);
    return rolls.map(e=>[e.face,e.damage]);
  }
  const ordinary=attacks(null,5,0,false);assert.deepEqual(attacks('incapacitated',5,0,false),ordinary);
  const near=attacks('unconscious',5,1,true);assert(near.some(([f,d])=>f!==20&&d>0));
  const far=attacks('unconscious',15,0,false);assert.deepEqual(far,ordinary);assert(far.some(([,d])=>d===0));
  assert.deepEqual(attacks('unconscious',15,0,false,{gift:true}),far);
  attacks('prone',5,1,false);attacks('prone',15,-1,false);
  attacks('unconscious',5,0,true,{proneDragon:true});
});
console.log(JSON.stringify({boundaryChecks:checks,rankEligible:binding.rankEligible}));
