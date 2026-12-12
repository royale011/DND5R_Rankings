import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {readFileSync} from 'node:fs';
const address=process.argv[2];assert(address,'node tests/adventure_mountain.mjs ADDRESS');
const url=n=>pathToFileURL(address+'/adventure/'+n);
const {openMountain,playMountain,ids}=await import(url('mountain.mjs'));
const {doorwayVisibility}=await import(url('mountain_turns.mjs'));
const {chooseMountainAction}=await import(url('mountain_policy.mjs'));
const data=JSON.parse(readFileSync(address+'/adventure/mountain-binding.json'));
const hist=(t,name)=>t.referee.registry.history.filter(h=>h.action===name);
const clean=t=>assert.deepEqual(t.result().coverage.executionFaults,[]);
const walk=(t,to)=>{while(t.player.inCombat()&&t.player.now()<to)t.player.wait(t.player.now()+1);};
const start=(t,light=true)=>{if(light)t.player.prepare();assert(t.player.enter());};

test('source cohort completes the whole four-person entrance and withdrawal chain',()=>{
 const t=openMountain({seed:1}),actors=t.day.party.slice(),ios=t.party.actors.map(m=>m.io),before=actors.map(a=>[...a.slots]);
 const r=playMountain(t);clean(t);assert.equal(r.coverage.routeVerified,true);assert.equal(r.score,null);assert.equal(r.coverage.complete,false);
 assert.deepEqual(Object.keys(r.state.reached).sort(),[...ids].sort());assert.deepEqual(Object.keys(r.state.departed).sort(),[...ids].sort());
 assert(r.actors.every(a=>a.at==='outside'&&!a.dead));assert.equal(r.objectives.withdrawal.last,Math.max(...Object.values(r.state.departed)));
 for(let i=0;i<4;i++){assert.equal(t.day.party[i],actors[i]);assert.equal(t.party.actors[i].io,ios[i]);assert(actors[i].slots.every((n,j)=>n<=before[i][j]));}
 assert(actors[0].slots.some((n,j)=>n<before[0][j]));assert(r.actors.some(a=>a.hp<a.io.state.maxHp));
 assert(Math.abs(t.day.hours-r.at/3600)<1e-9);assert(r.loans.carried.every(l=>l.lb<=l.capacity));
 assert.equal(t.session.position('Arrows').holder,'rogue');assert.equal(r.ammunitionStorage.container,'Quiver');assert.equal(r.ammunitionStorage.carrier,'rogue');assert.equal(t.session.position('Arrows').at,'outside');assert.equal(r.loans.spellbook.lb,3);assert(r.loans.items.some(i=>i.name==='Quiver'));
 for(const a of r.actors)assert.deepEqual(t.session.position(a.id).at,a.at);
});

test('two or three capable members outside cannot stand in for the last original member',()=>{
 const t=openMountain({seed:1});start(t);while(t.player.inCombat()&&t.player.now()<100&&Object.keys(t.result().state.reached).length<4)t.player.wait(t.player.now()+1);assert.equal(Object.keys(t.result().state.reached).length,4);
 t.player.order('warlock',{goal:'hold'});walk(t,60);clean(t);
 const r=t.result();assert(Object.keys(r.state.departed).length>=2);assert(!Object.hasOwn(r.state.departed,'warlock'));
 assert.equal(r.coverage.routeVerified,false);assert.notEqual(r.objectives.withdrawal.met,true);assert.notEqual(t.session.position('warlock').at,'outside');
});

test('one entrant is not a party-wide entrance; declarations outside do not move anybody',()=>{
 const t=openMountain({seed:1,pace:'fast'});for(const id of ['wizard','cleric','warlock'])t.player.order(id,{goal:'hold'});
 start(t);walk(t,25);clean(t);assert(Object.keys(t.result().state.reached).length<4);assert.notEqual(t.result().objectives.entrance.met,true);
 for(const id of ['wizard','cleric','warlock'])assert.equal(t.session.position(id).at,'outside');
});

test('normal movement uses real lane length; Dash and Cunning Action spend their own channels',()=>{
 const ordinary=openMountain({seed:1}),fast=openMountain({seed:1,pace:'fast'});playMountain(ordinary);start(fast);walk(fast,60);clean(ordinary);clean(fast);
 const normal=hist(ordinary,'movement').filter(h=>h.id==='rogue'&&h.from>h.to),quick=hist(fast,'movement').filter(h=>h.id==='rogue');
 assert(normal.length>=3);assert(quick.some(h=>h.feet>30));assert(hist(fast,'Cunning Action: Dash').length);assert(hist(fast,'Dash').length);
 for(const t of [ordinary,fast])for(const m of hist(t,'movement'))assert(m.cost<=m.budget+1e-7);
 const points=ordinary.referee.registry.positions().map(p=>p.point);for(let i=0;i<4;i++)for(let j=i+1;j<4;j++)assert(Math.abs(points[i][1]-points[j][1])>=5);
});

test('actual dead messengers cannot deliver an alarm or instantiate reinforcement replacements',()=>{
 const t=openMountain({seed:20});const r=playMountain(t);clean(t);
 assert(r.state.npcs.filter(n=>['Wark','Thark'].includes(n.id)).every(n=>n.hp===0));
 assert.equal(r.state.relay,null);assert.equal(hist(t,'reinforcement-march').length,0);
 assert(hist(t,'npc-damage').some(h=>h.after===0));assert.equal(r.state.npcs.length,18);
});

test('door closer actually moves, cannot stand in a PC, and only a real aperture occupant blocks closing',()=>{
 const t=openMountain({seed:1});playMountain(t);clean(t);
 assert(hist(t,'closer-movement').some(h=>h.to===45));assert(hist(t,'npc-damage').some(h=>h.id==='archer-1'&&h.after===0));assert.equal(hist(t,'close-and-bar').length,0);
 const blocked=openMountain({seed:3});start(blocked);walk(blocked,45);clean(blocked);
 const points=new Map(ids.map((id,i)=>[id,[0,[-7.5,-2.5,2.5,7.5][i],0]]));let nearButNotInOpening=false;
 for(const h of blocked.referee.registry.history){
  if(h.action==='movement')points.set(h.id,h.point);
  if(h.action==='close-and-bar'){
   assert.deepEqual(h.point,[95,0,0]);assert.equal(h.freeInteraction,'close door');assert.equal(h.main,'place bar');
   assert(![...points.values()].some(p=>Math.abs(p[0]-90)<2.5-1e-8&&Math.abs(p[1])<6.5));
   nearButNotInOpening ||= [...points.values()].some(p=>Math.hypot(p[0]-90,p[1])<=5);
  }
 }
 assert(nearButNotInOpening);assert(hist(blocked,'force-door').every(h=>h.modifier===-1&&h.dc===20&&!h.passed));
});

test('source reinforcements traverse after a real messenger without replacing the wounded NPC',()=>{
 for(const variant of ['card','book']){
  const t=openMountain({seed:1,variant,pace:'fast'}),original=t.referee.registry.rows.find(r=>r.id==='Yarrack'),body=original.e;body.hp=11;
  t.player.order('rogue',{goal:'hold'});start(t);const held=new Set();
  while(t.player.inCombat()&&t.player.now()<40&&t.referee.registry.point('wizard')!==100){
   t.player.wait(t.player.now()+1);
   for(const id of ['cleric','warlock'])if(!held.has(id)&&t.referee.registry.point(id)>=55){t.player.order(id,{goal:'hold'});held.add(id);}
  }
  assert.equal(t.referee.registry.point('wizard'),100);
  for(const id of ['wizard','cleric','warlock'])t.player.order(id,{goal:'withdraw',pace:'fast'});
  walk(t,110);clean(t);const r=t.result(),relay=r.state.relay;assert(relay&&['Wark','Thark'].includes(relay.actorId));
  assert(r.actors.filter(a=>!a.dead).every(a=>a.at==='outside'));assert(r.actors.find(a=>a.id==='wizard').dead);assert.equal(t.session.position('wizard').at,'fort');
  const arrivals=hist(t,'reinforcement-arrived');assert(arrivals.some(h=>h.id==='Yarrack'));assert(arrivals.some(h=>h.id==='Great Ulfe'));
  for(const e of arrivals){const row=r.state.npcs.find(n=>n.id===e.id);assert.equal(row.hp,e.hp);assert.equal(row.zone,'cave5');assert.equal(t.session.position(row.id).at,'cave5');
   const march=hist(t,'reinforcement-march').filter(h=>h.id===e.id);assert(march.length>=2);assert(march.every(h=>h.at>=relay.at&&h.feet<=h.speed));
   assert.equal(march.reduce((n,h)=>n+h.feet,0),e.feet);
  }
  const y=arrivals.find(h=>h.id==='Yarrack');assert(y.at>=(variant==='card'?r.state.entryClock+24:relay.at+24));
  assert.equal(y.feet,variant==='card'?60:120);assert.equal(original.e,body);assert.equal(y.hp,11);
  assert.equal(r.objectives.entrance.met,false);assert.notEqual(r.objectives.withdrawal.met,true);
 }
});

test('cutting a rope is an actual attack against AC 11/HP 8, with no automatic timer cut',()=>{
 const t=openMountain({seed:1});playMountain(t);clean(t);const cuts=hist(t,'cut-support-rope');assert(cuts.length);
 for(const c of cuts){assert(['rope-cutter','east-runner'].includes(c.actorId));assert(c.reach<=5);assert.equal(c.ac,11);assert(c.before<=8);
  assert.equal(c.after,Math.max(0,c.before-c.raw));if(!c.hit)assert.equal(c.raw,0);}
 const noAlarm=openMountain({seed:1});for(const id of ids)noAlarm.player.order(id,{goal:'hold'});start(noAlarm);walk(noAlarm,70);clean(noAlarm);
 assert.equal(hist(noAlarm,'cut-support-rope').length,0);assert.equal(hist(noAlarm,'close-and-bar').length,0);assert.equal(noAlarm.result().state.alarm,null);
});

test('same public view and own resources gives the same decision after hidden HP changes',()=>{
 const t=openMountain({seed:1});const a=t.player.view('wizard').observation.visible.local;
 t.referee.registry.rows.find(r=>r.id==='Yarrack').e.hp=1;
 const b=t.player.view('wizard').observation.visible.local;assert.deepEqual(a,b);assert.deepEqual(chooseMountainAction(a),chooseMountainAction(b));
 start(t);walk(t,12);clean(t);const before=t.player.view('wizard').observation.visible.local;assert(before.foes.length>0);
 for(const n of t.referee.registry.rows)if(before.foes.some(f=>f.id===n.id))n.e.hp=Math.max(1,n.e.hp-1);
 const after=t.player.view('wizard').observation.visible.local;assert.deepEqual(before,after);assert.deepEqual(chooseMountainAction(before),chooseMountainAction(after));
 assert.notDeepEqual(before.foes,a.foes);assert(Object.isFrozen(before));
});

test('interrupted paid Light does not illuminate the far side or reset a turn',()=>{
 const t=openMountain({seed:1});const q=t.player.startLight();assert(q&&q.duration===6);t.player.wait(3);
 assert(t.session.interrupt('cleric','declared interruption probe','project:mountain-boundary-test'));t.player.wait(6);
 assert.equal(t.player.view('cleric').observation.visible.local.light,false);
 assert(t.session.audit().some(e=>e.type==='payment'&&e.actorId==='cleric'));assert(t.session.audit().some(e=>e.type==='interruption'));
 assert.equal(t.player.now(),6);clean(t);
});

test('empty spell slots / ammunition are ordinary unavailability, not phantom payment or an execution fault',()=>{
 const t=openMountain({seed:5});t.day.party[0].slots.fill(0);t.referee.stock.arrows=0;start(t);walk(t,45);clean(t);
 assert.equal(hist(t,'Magic Missile').filter(h=>h.actorId==='wizard').length,0);assert.equal(hist(t,'Shortbow').length,0);
 assert(hist(t,'Ray of Frost').length>0);assert(t.day.party[0].slots.every(n=>n===0));
});

test('unapproved source refuses the real entrance and cannot certify objective outcomes',()=>{
 const t=openMountain({seed:1,source:'unseen'});assert.throws(()=>t.player.enter(),/unapproved/);const r=t.result();
 assert.equal(r.score,null);assert.equal(r.coverage.routeVerified,false);assert.equal(r.objectives.entrance.met,null);
 assert(r.coverage.material.some(g=>/not approved/.test(g.reason)));assert.equal(r.state.started,false);
});

test('declared scope pins original printings and leaves alternate entry / unbound capabilities visible',()=>{
 assert(data.refs.Orc.ref.includes('bestiary-mm.json#/monster/297'));assert(data.refs['Great Ulfe'].ref.includes('bestiary-tftyp.json#/monster/36'));
 assert.equal(data.picks.length,4);assert(data.picks.every(p=>p.split(':')[1]==='3'));
 const r=openMountain().result();assert(r.coverage.candidateGaps.some(g=>g.includes('chimney')));assert(r.coverage.candidateGaps.some(g=>g.includes('Misty Step')));
 assert(r.coverage.characterGaps.length);assert.equal(r.coverage.rankEligible,false);
});


test('living 0 HP stays a transport gap and stable recovery uses the original clock and Actor',()=>{
 const t=openMountain({seed:7});for(const a of t.day.party)a.hp=1;t.day.party[1].slots.fill(0);const rogue=t.day.party[3];playMountain(t,{until:180});clean(t);
 assert.equal(rogue.hp,0);assert.equal(rogue.dead,false);assert.equal(rogue.stable,true);
 assert.equal(t.session.position('Shortbow').holder,null);assert.notEqual(t.session.position('rogue').at,'outside');
 assert(t.result().coverage.material.some(g=>g.reason.includes('carrying/dragging')));assert.equal(t.result().coverage.routeVerified,false);
 const due=hist(t,'stable-recovery-scheduled').filter(h=>h.id==='rogue').at(-1).due;assert(Number.isFinite(due));t.player.wait(due-1);assert.equal(rogue.hp,0);
 t.player.wait(due);assert.equal(t.day.party[3],rogue);assert.equal(rogue.hp,1);assert.equal(rogue.prone,true);
 assert.equal(rogue.failures,0);assert.equal(rogue.successes,0);assert.equal(t.session.position('Shortbow').holder,null);
 assert.equal(t.result().coverage.routeVerified,false);clean(t);
});

test('actual Healing Word spends the cleric slot, preserves Prone, and precedes a paid movement stand',()=>{
 const t=openMountain({seed:14});t.player.order('rogue',{main:'dodge'});playMountain(t,{until:30});clean(t);
 const heals=hist(t,'hp-restored');assert(heals.some(h=>h.before.hp===0&&h.after.hp>0&&h.after.prone));
 const payments=t.session.audit().flatMap(e=>e.payments??[]).filter(p=>p.spell==='Healing Word');
 assert.equal(payments.length,heals.length);assert(payments.every(p=>p.actorId==='cleric'&&p.kind==='Actor.pay'&&p.family==='slot'));
 for(const h of heals)if(hist(t,'stand').some(s=>s.id===h.actorId&&s.at>h.at))assert(hist(t,'stand').filter(s=>s.id===h.actorId&&s.at>h.at).every(s=>s.spent===15));
});

test('wounded-resource boundary is not reset: actual hostile hits lead to death saves and death',()=>{
 const t=openMountain({seed:1});for(const a of t.day.party)a.hp=1;t.day.party[1].slots.fill(0);
 const r=playMountain(t,{until:120});clean(t);assert(r.actors.some(a=>a.dead));assert(hist(t,'death-save').length);
 assert(hist(t,'injury').some(h=>h.before.hp===1&&h.after.hp===0));assert.equal(hist(t,'hp-restored').length,0);
 assert.equal(r.coverage.routeVerified,false);assert.notEqual(r.objectives.withdrawal.met,true);
});


test('vision, Prone and intervening bodies are adjudicated at the actual attack',()=>{
 const t=openMountain({seed:1,pace:'fast'});playMountain(t,{until:90});clean(t);
 const attacks=t.referee.registry.history.filter(h=>['Longbow','Javelin','Greataxe','Opportunity Attack'].includes(h.action));
 assert(attacks.length);assert(attacks.some(h=>h.attackerVisible===false));
 for(const h of attacks){assert([0,2].includes(h.cover.bonus));assert.equal(h.ac,t.day.party[ids.indexOf(h.target)].p.ac+h.cover.bonus);
  if(h.targetProne&&!h.targetUnconscious&&h.range>5&&h.attackerVisible)assert.equal(h.edge,-1);
 }
});


test('same-second attacks before the actual owner turn still face Dodge; movement exhaustion does not end it',()=>{
 const t=openMountain({seed:6});t.player.order('rogue',{main:'dodge'});playMountain(t,{until:48});clean(t);
 const h=t.referee.registry.history;let active=null,count=0;
 for(let n=0;n<h.length;n++){const e=h[n];if(e.action==='Dodge-ended'&&e.id==='rogue')active=null;
  if(e.action==='Dodge'&&e.actorId==='rogue'&&e.benefits)active=e;
  if(active&&e.target==='rogue'&&e.attackerVisible&&!e.targetProne&&!e.targetUnconscious&&e.faces&&e.at>=active.at+6){
   assert.equal(e.dodgeActive,true);assert.equal(e.edge,-1);assert.equal(e.faces.length,2);
   const end=h.slice(n+1).find(q=>q.action==='Dodge-ended'&&q.id==='rogue');assert.equal(end.at,e.at);count++;
  }
 }
 assert(count>0);assert(hist(t,'movement').some(m=>m.id==='rogue'&&m.cost>29));
});

test('Dodge benefits end on actual incapacitation and Healing Word does not revive that old action',()=>{
 const t=openMountain({seed:14});t.player.order('rogue',{main:'dodge'});start(t);walk(t,22);clean(t);
 const end=hist(t,'Dodge-ended').find(h=>h.id==='rogue'&&h.reason==='incapacitated');assert(end);
 const heal=hist(t,'hp-restored').find(h=>h.actorId==='rogue'&&h.at>end.at);assert(heal&&heal.after.hp>0&&heal.after.prone);
 assert.equal(heal.dodgeAfter,false);assert.equal(t.day.party[3].mountainDodging,false);
 assert(!hist(t,'Dodge').some(h=>h.actorId==='rogue'&&h.at>end.at&&h.at<=heal.at));
});

test('current Speed 0 and independent incapacitation are labeled state-boundary probes, not invented spells',()=>{
 for(const mode of ['speed','incapacitated','special']){
  const t=openMountain({seed:6});t.player.order('rogue',{main:'dodge'});start(t);walk(t,12);
  const a=t.day.party[3];assert(a.mountainDodging);const speed=a.p.speed;
  if(mode==='speed')a.p.speed=0;else if(mode==='special')a.special.incapacitated=true;else a.incapacitated=true;
  t.player.wait(t.player.now()+1);assert.equal(a.mountainDodging,false);
  if(mode==='speed')a.p.speed=speed;else if(mode==='special')a.special.incapacitated=false;else a.incapacitated=false;
  assert.equal(a.mountainDodging,false);assert(hist(t,'Dodge-ended').some(h=>h.id==='rogue'&&h.reason===(mode==='speed'?'speed-zero':'incapacitated')));clean(t);
 }
});

test('a move from concealed staging still provokes at the actual reach-exit point',()=>{
 const t=openMountain({seed:1,pace:'fast'});start(t);t.player.wait(6);clean(t);
 const oa=hist(t,'Opportunity Attack').find(h=>h.actorId==='Thark'&&h.target==='rogue');assert(oa);
 assert.equal(oa.at,6);assert.equal(oa.weapon,'Greataxe');assert.equal(oa.range,5);assert.equal(oa.targetPoint[0],60);
 assert.equal(oa.reaction,1);assert.equal(oa.reactionRemaining,false);
 const step=t.referee.registry.history.findIndex(h=>h===oa),prefix=t.referee.registry.history.slice(0,step).findLast(h=>h.action==='move-zone'&&h.id==='rogue');assert(prefix);
 assert.equal(t.session.position('rogue').at,'ramp');assert.equal(t.referee.registry.rows.find(r=>r.id==='Thark').react,false);
});

test('door movement, attacks and vision use the same complete body boxes and the inside stair route',()=>{
 const t=openMountain({seed:1,pace:'fast'});playMountain(t,{until:50});clean(t);
 const lane={wizard:-7.5,cleric:-2.5,warlock:2.5,rogue:7.5};
 // Execute the installed, already manifest-verified pure geometry declaration.
 // The assertion below is independent of that formula: a full body may not
 // intersect the stone outside the aperture, including between endpoints.
 const installed=readFileSync(address+'/adventure/mountain_turns.mjs','utf8');
 const begin=installed.indexOf('const point='),end=installed.indexOf(',distance=',begin);assert(begin>=0&&end>begin);
 const physical=Function(installed.slice(begin,end)+';return point;')();
 const overlapDecl=installed.split('\n').find(line=>line.startsWith('const overlap='));assert(overlapDecl);
 const overlaps=Function(overlapDecl+';return overlap;')();
 assert.equal(overlaps([95,0,5.1],[95,0,0],6,6),true);assert.equal(overlaps([95,0,5.1],[95,0,0],6,1),false);
 for(const m of hist(t,'movement'))assert.deepEqual(m.point,physical(m.to,lane[m.id]));
 for(const m of hist(t,'movement'))for(let x=Math.min(m.from,m.to);x<=Math.max(m.from,m.to)+1e-8;x+=0.125){
  if(x+2.5>90&&x-2.5<90){const p=physical(x,lane[m.id]);assert(Math.abs(p[1])+2.5<=4+1e-8);}
 }
 for(const m of [...hist(t,'closer-movement'),...hist(t,'closer-return')]){
  assert(m.feet<=m.budget);assert.equal(m.routeFeet,45);if(m.to>=20)assert.equal(m.point[0],95);if(m.to<=20)assert.equal(m.point[2],15);
 }
 assert(!t.referee.registry.history.some(h=>h.action==='Javelin'&&h.actorId.startsWith('archer-')));
});

test('stone wall Total Cover clips the open door in both directions; partial clipping is not guessed as an AC bonus',()=>{
 assert.equal(doorwayVisibility([30,2.5,0],[100,12.5,0]).visibility,'none');
 assert.equal(doorwayVisibility([100,12.5,0],[30,2.5,0]).visibility,'none');
 assert.equal(doorwayVisibility([84,3.5,0],[100,12.5,0]).visibility,'partial');
 const t=openMountain({seed:1});start(t);walk(t,17);clean(t);
 const decisions=hist(t,'pc-decision').filter(h=>h.id==='warlock'&&h.at===17);assert.equal(decisions.length,1);
 assert(!decisions[0].view.foes.some(f=>f.id==='Thark'));
 assert(!hist(t,'Eldritch Blast').some(h=>h.actorId==='warlock'&&h.target==='Thark'&&h.at===17));
});

test('eastern cutting requires a real warning receipt and each NPC projectile is charged to its own stock',()=>{
 const t=openMountain({seed:1});playMountain(t);clean(t);
 for(const cut of hist(t,'cut-support-rope')){
  const receipt=hist(t,'east-warning-received').find(h=>h.to===cut.actorId);assert(receipt&&receipt.at<=cut.at&&receipt.range<=60);
  assert(['Wark','Thark'].includes(receipt.from));assert(receipt.fromPoint[0]>=90);
 }
 const r=t.result();for(const n of r.state.npcs){const spent=hist(t,'npc-projectile-spent').filter(h=>h.actorId===n.id);
  assert.equal(n.ammunition.arrows,(n.id.startsWith('archer-')?20:0)-spent.filter(h=>h.weapon==='Longbow').length);
  assert.equal(n.ammunition.javelins,(n.id.startsWith('archer-')?0:4)-spent.filter(h=>h.weapon==='Javelin').length);
 }
});

test('material-gap stopping is not mislabeled as a horizon or a party defeat',()=>{
 const t=openMountain({seed:1,pace:'fast'});const r=playMountain(t,{until:100});clean(t);
 assert.equal(r.coverage.routeVerified,false);assert.equal(r.runState,'implementation-gap');
 assert(r.coverage.material.some(g=>g.reason.includes('counterattack')));
 assert(!r.coverage.material.some(g=>/horizon reached|Post-defeat|No active party member/.test(g.reason)));
});


test('unseen real waypoint visits are not a party oracle; reunited public views and choices stay equal',()=>{
 function branch(goal){
  const t=openMountain({seed:1});for(const id of ids)t.player.order(id,{goal:'hold',main:'wait'});
  t.player.order('rogue',{goal,pace:'fast',main:'wait'});start(t);
  while(t.player.inCombat()&&t.player.now()<18){t.player.wait(t.player.now()+1);if(t.player.now()===12)t.player.order('rogue',{goal:'withdraw'});}
  assert.equal(t.referee.registry.point('rogue'),20);clean(t);return t;
 }
 const visited=branch('enter'),onlyDoor=branch('doorway');
 assert(Object.hasOwn(visited.result().state.reached,'rogue'));assert(!Object.hasOwn(onlyDoor.result().state.reached,'rogue'));
 for(const id of ids.filter(id=>id!=='rogue')){
  const a=visited.player.view(id).observation.visible.local,b=onlyDoor.player.view(id).observation.visible.local;
  assert.deepEqual(a,b);assert.deepEqual(chooseMountainAction(a),chooseMountainAction(b));
  assert.equal(a.allies.find(x=>x.id==='rogue').arrivalKnown,false);assert(!a.knownArrivals.includes('rogue'));
  assert(!visited.result().state.observedArrivals[id].some(p=>p.subject==='rogue'));
 }
 assert(visited.player.view('rogue').observation.visible.local.knownArrivals.includes('rogue'));
});

test('unseen companion coordinates and condition flags are redacted, including private state-boundary changes',()=>{
 const t=openMountain({seed:1});for(const id of ids)t.player.order(id,{goal:'hold',main:'wait'});
 t.player.order('rogue',{goal:'enter',pace:'fast',main:'wait'});start(t);walk(t,12);clean(t);
 assert.equal(t.referee.registry.point('rogue'),100);
 const before=t.player.view('wizard').observation.visible.local,other=before.allies.find(a=>a.id==='rogue');
 assert.deepEqual(other,{id:'rogue',visible:false,arrivalKnown:false});
 // An explicitly labeled projection boundary, not a claimed damage spell.
 const a=t.day.party[3];a.hp=0;a.dead=true;a.prone=true;
 const after=t.player.view('wizard').observation.visible.local;
 assert.deepEqual(before,after);assert.deepEqual(chooseMountainAction(before),chooseMountainAction(after));
});

test('the source-lit western hall permits direct party observation without a carried Light spell',()=>{
 const t=openMountain({seed:1});start(t,false);
 while(t.player.inCombat()&&t.player.now()<90&&Object.keys(t.result().state.reached).length<4)t.player.wait(t.player.now()+1);
 clean(t);assert.equal(Object.keys(t.result().state.reached).length,4);
 for(const id of ids){const v=t.player.view(id).observation.visible.local;
  assert.equal(v.light,false);assert.equal(v.illumination.kind,'western-braziers');
  assert.equal(v.phase,'retreat');assert.deepEqual([...v.knownArrivals].sort(),[...ids].sort());
  assert(v.allies.every(a=>a.visible&&a.arrivalKnown));
 }
 assert(hist(t,'arrival-observed').some(e=>e.observer!==e.subject&&e.via==='visible-at-waypoint'));
});

test('private global completion does not set an unconscious observer phase; genuine recovery does not invent missed observations',()=>{
 const t=openMountain({seed:1});start(t);
 while(t.player.inCombat()&&t.player.now()<60&&t.referee.registry.point('wizard')!==100)t.player.wait(t.player.now()+1);
 assert.equal(t.referee.registry.point('wizard'),100);
 // Awareness/resource boundary at a genuinely reached point; no invented spell.
 const wizard=t.day.party[0];wizard.hp=0;wizard.stable=true;wizard.prone=true;t.day.party[1].slots.fill(0);
 while(t.player.inCombat()&&t.player.now()<100&&t.result().state.phase!=='retreat')t.player.wait(t.player.now()+1);
 assert.equal(t.result().state.phase,'retreat');
 let v=t.player.view('wizard').observation.visible.local;assert.equal(v.phase,'entry');assert(v.knownArrivals.length<4);
 assert(v.allies.filter(a=>a.id!=='wizard').every(a=>!a.visible&&!Object.hasOwn(a,'point')));
 const due=hist(t,'stable-recovery-scheduled').filter(h=>h.id==='wizard').at(-1).due;t.player.wait(due);
 assert.equal(wizard.hp,1);v=t.player.view('wizard').observation.visible.local;
 assert.equal(v.phase,'entry');assert(v.knownArrivals.length<4);assert.equal(chooseMountainAction(v).goal,100);
 assert(!t.result().state.observedArrivals.wizard.some(p=>p.subject==='cleric'||p.subject==='warlock'));clean(t);
});
