import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const address=process.argv[2];assert(address,'node tests/adventure_giants.mjs ADDRESS');
const {openGiants,playGiants,ids}=await import(pathToFileURL(address+'/adventure/giants.mjs'));
const {chooseGiantsAction}=await import(pathToFileURL(address+'/adventure/giants_policy.mjs'));
const data=JSON.parse(readFileSync(address+'/adventure/giants-binding.json'));
const cache=new Map(),hist=(t,name)=>t.referee.registry.history.filter(h=>h.action===name);
const clean=t=>assert.deepEqual(t.result().coverage.executionFaults,[]);
const walk=(t,to)=>{while(t.player.inCombat()&&t.player.now()<to)t.player.wait(t.player.now()+1);};
function run(seed,order=null){const key=JSON.stringify([seed,order]);if(!cache.has(key)){const t=openGiants({seed});if(order)t.player.order(...order);playGiants(t,{until:180});clean(t);cache.set(key,t);}return cache.get(key);}
const COMPLETE=7;

test('four real source PCs, four preselected special NPCs and all 31 raiders enroll unchanged',()=>{
 const t=openGiants({seed:7}),r=t.result(),ns=r.state.npcs;
 assert.equal(t.day.party.length,4);assert(t.day.party.every(a=>a.p.level===5));
 assert.equal(ns.length,44);assert.deepEqual(ns.filter(n=>n.ownerPC!==null).map(n=>n.kind),data.allies);
 const counts=Object.fromEntries(['Fire Giant','Orog','Orc','Axe Beak','Magmin'].map(k=>[k,ns.filter(n=>n.kind===k).length]));
 assert.deepEqual(counts,{'Fire Giant':2,Orog:5,Orc:6,'Axe Beak':6,Magmin:12});
 assert.equal(ns.filter(n=>n.team==='raiders').reduce((n,r)=>n+r.hp,0),846);
 assert(!ns.some(n=>['Narth Tezrin','Othovir'].includes(n.kind)));assert.equal(ns.find(n=>n.id==='buster').hp,19);
 assert.equal(t.day.party[0].p.ac,13);assert(r.loans.carried.every(x=>x.capacity===120&&x.lb<=120));
 assert(r.loans.replacementCp>0);assert.equal(t.session.position('rod').holder,'ildmane');assert.equal(t.session.position('fragment').holder,null);
 assert.throws(()=>t.player.wait(1),/Enter the highsun/);
});

test('book-clock completes ten separately paid digs, a separate pull, real custody and actual exit',()=>{
 const t=run(COMPLETE),r=t.result(),dig=hist(t,'dig'),pull=hist(t,'pull-free');
 assert.equal(dig.length,10);assert.deepEqual(dig.map(x=>x.after),[1,2,3,4,5,6,7,8,9,10]);assert.equal(pull.length,1);
 assert(pull[0].at>=dig.at(-1).at);const carry=hist(t,'fragment-custody')[0],exit=hist(t,'fragment-carried-away')[0];
 assert(carry&&exit&&exit.at>carry.at);assert.equal(carry.weightLb,1000);assert.equal(carry.hands,2);
 assert.equal(t.session.position('fragment').holder,exit.id);assert.equal(t.session.position('fragment').at,'north-exit');
 assert.equal(r.state.fragment.escapedAt,exit.at);assert.equal(r.state.fragment.xy,null);assert.deepEqual(r.state.fragment.lastLocalPoint,exit.point);
 assert.equal(r.objectives.fragment.preserved,false);assert.equal(r.score,null);assert.equal(r.coverage.rankEligible,false);assert(r.coverage.scopeGaps.some(g=>g.material));
 const native=t.session.audit().filter(e=>e.type==='native-step'&&e.result).at(-1);assert.equal(native.result.initial,846);
 assert.equal(native.result.killed,r.state.npcs.filter(n=>n.team==='raiders'&&n.dead).length);
});

test('R5 is not an automatic departure and a cutoff never preserves the fragment',()=>{
 const t=openGiants({seed:COMPLETE});t.player.enter();walk(t,24);clean(t);const r=t.result();
 assert.equal(r.state.fragment.escapedAt,null);assert.equal(hist(t,'pull-free').length,0);assert.equal(r.objectives.fragment.preserved,null);
 assert.equal(r.score,null);assert(r.state.fragment.work<10);assert.equal(t.session.position('fragment').holder,null);
});

test('Actor, source IO, spell balances, ammunition, wounds and the day clock remain continuous',()=>{
 const t=openGiants({seed:COMPLETE}),actors=t.day.party.slice(),ios=t.party.actors.map(m=>m.io),slots=actors.map(a=>[...a.slots]);
 playGiants(t,{until:180});clean(t);const r=t.result();
 for(let i=0;i<4;i++){assert.equal(t.day.party[i],actors[i]);assert.equal(t.party.actors[i].io,ios[i]);assert(actors[i].slots.every((n,j)=>n<=slots[i][j]));}
 assert(hist(t,'Magic Missile').length);assert(actors[0].slots.some((n,j)=>n<slots[0][j]));assert(actors.some(a=>a.hp<a.p.hp));
 assert.equal(r.ammunition.holder,'rogue');assert(r.ammunition.remaining<20);assert(Math.abs(t.day.hours-r.at/3600)<1e-9);
 for(const n of [...r.state.pcs,...r.state.npcs])assert.equal(t.session.position(n.id).at,n.zone);
 const before=actors.map(a=>[a.hp,[...a.slots]]);for(const id of ids)t.player.view(id);assert.deepEqual(actors.map(a=>[a.hp,[...a.slots]]),before);
});

test('special NPCs immediately follow their PC; controlled mounts do not acquire an extra Beak turn',()=>{
 const t=run(COMPLETE),ns=t.referee.registry.rows;
 const turns=t.session.audit().filter(e=>e.type==='native-step'&&e.boundary?.kind==='turn'&&e.boundary.round===1).map(e=>e.boundary.index);
 for(let i=0;i<4;i++)assert.equal(turns[turns.indexOf(i)+1],16+i);
 for(const [i,r] of ns.entries())if(r.controlledBy!==undefined)assert(!turns.includes(16+i));
 assert(hist(t,'controlled-mount').length);assert(!hist(t,'Beak').length);assert(!hist(t,'Hooves').length);assert(!hist(t,'Opportunity Attack').some(h=>h.id==='buster'||h.id.startsWith('civil-')));
 for(const e of t.session.audit().filter(e=>e.adapterId==='giants-source'&&e.payment)){
  if(e.payment.timing==='native-controlled-mount'){const r=ns.find(r=>r.id===e.actorId);assert.equal(e.boundary.index,16+r.controlledBy);assert(['Dash','Disengage','Dodge'].includes(e.payment.claim));}
  else assert.equal(e.boundary.index,ids.includes(e.actorId)?ids.indexOf(e.actorId):16+ns.findIndex(r=>r.id===e.actorId));
 }
});

test('each civilian moves to its own endpoint; arrival is neither immortality nor delivery of everyone',()=>{
 const t=run(COMPLETE),r=t.result(),civ=r.state.npcs.filter(n=>n.id.startsWith('civil-'));
 assert.equal(civ.length,8);assert.equal(r.objectives.civilians.required.length,8);assert.equal(r.objectives.civilians.allAliveAtSafety,false);
 assert(hist(t,'civilian-arrived').filter(h=>h.group!=='owned-horse').length>0);
 for(const e of hist(t,'civilian-arrived')){assert(e.point[1]<=-240);assert(hist(t,'movement-budget').some(h=>h.id===e.id&&h.at<=e.at&&h.feet>0));}
 assert(civ.some(n=>n.arrived!==null&&n.dead));assert(hist(t,'damage').some(h=>civ.some(c=>c.id===h.id&&c.arrived!==null&&h.at>=c.arrived)));
});

test('real observation is required before an actual report reaches Darathra; Twelve do not teleport back',()=>{
 const t=run(COMPLETE);assert(hist(t,'origin-observed').length);assert(hist(t,'origin-delivered').length);
 for(const e of hist(t,'origin-delivered')){assert(e.at>=e.basis.at);assert.equal(e.to,'darathra');assert(e.range<=60);assert(hist(t,'origin-observed').some(h=>h.observer===e.from&&h.at===e.basis.at));}
 assert.equal(t.result().objectives.twelve.returned,false);
 const silent=openGiants({seed:COMPLETE});for(const id of ids)silent.player.order(id,{report:false});playGiants(silent,{until:30});clean(silent);
 assert(hist(silent,'origin-observed').length);assert.equal(hist(silent,'origin-delivered').length,0);assert.equal(silent.result().state.evidence,null);
});

test('same public views ignore private positive enemy HP and omit future recovery rolls',()=>{
 const t=openGiants({seed:1}),before=ids.map(id=>t.player.view(id).observation.visible.local);
 for(const r of t.referee.registry.rows.filter(r=>r.team==='raiders'))r.e.hp=Math.max(1,r.e.hp-2);
 const after=ids.map(id=>t.player.view(id).observation.visible.local);assert.deepEqual(before,after);
 assert.deepEqual(before.map(chooseGiantsAction),after.map(chooseGiantsAction));
 for(const v of before){assert(!JSON.stringify(v).includes('digActions'));assert(v.foes.every(f=>!('hp' in f)));assert(v.allies.every(f=>!('failures' in f)&&!('recoveryDue' in f)));}
 const decisions=hist(run(COMPLETE),'pc-decision').filter(h=>h.id==='wizard');assert(decisions.some(h=>h.choice.main==='Magic Missile'));assert(decisions.some(h=>h.choice.main==='Dodge'));
});

test('real fire directives precede actual Touch damage; object and ongoing creature fire are distinct',()=>{
 const t=run(COMPLETE),touch=hist(t,'Touch object');assert(touch.length);
 for(const e of touch){assert(hist(t,'fire-target-received').some(h=>h.to===e.actorId&&h.target===e.target&&h.at<=e.at));assert.equal(e.ac,11);assert.equal(e.after,Math.max(0,e.before-e.raw));assert(e.before<=27);}
 for(const e of hist(t,'ignition-end-turn')){assert(e.raw>=1&&e.raw<=6);assert(hist(t,'creature-ignited').some(h=>h.id===e.id&&h.at<=e.at));}
 assert.equal(hist(t,'Rod of the Vonindod').length,1);assert.equal(t.result().state.npcs.find(n=>n.id==='ildmane').rodCharges,9);
});

test('all thrown javelins are distinct source-stock objects with actual landing custody',()=>{
 const t=run(COMPLETE),thrown=hist(t,'javelin-thrown');assert(thrown.length);assert.equal(new Set(thrown.map(x=>x.itemId)).size,thrown.length);
 for(const e of thrown)assert.equal(t.session.position(e.itemId).holder,null);
 for(const n of t.result().state.npcs.filter(n=>['Orc','Orog'].includes(n.kind)))assert.equal(n.stock.javelins,4-thrown.filter(h=>h.id===n.id).length);
 assert(hist(t,'javelin-flight').every(h=>t.session.position(h.id).at===h.to));
});

test('path receipts preserve actually traveled prefixes and per-body regions, including a mounted pair',()=>{
 const t=run(COMPLETE);for(const m of hist(t,'movement-budget')){assert(m.cost<=m.budget);assert.equal(m.feet,m.path.length*5);let previous=m.from;for(const p of m.path){assert.equal(Math.max(Math.abs(p[0]-previous[0]),Math.abs(p[1]-previous[1])),5);previous=p;}assert.deepEqual(m.to,previous);}
 assert(hist(t,'move-zone').some(h=>h.ids[0].startsWith('orc-')));assert(hist(t,'move-zone').some(h=>h.ids[0].startsWith('axe-')));
 for(const n of t.result().state.npcs)assert.equal(t.session.position(n.id).at,n.zone);
});

test('source approval and invented target IDs cannot create effects',()=>{
 const t=openGiants({seed:1,source:'unseen'}),before=t.day.party.map(a=>[a.hp,[...a.slots]]);
 assert.throws(()=>t.player.enter(),/unapproved/);assert.throws(()=>t.player.order('wizard',{target:'hidden-case-counter'}),/unbound/);
 assert.deepEqual(t.day.party.map(a=>[a.hp,[...a.slots]]),before);assert.equal(t.result().score,null);assert.equal(t.result().coverage.rankEligible,false);
});

test('no ammunition and no slots are ordinary unavailable choices, not execution faults',()=>{
 const t=openGiants({seed:1});t.referee.stock.arrows=0;t.party.actors[1].actor.slots.fill(0);t.player.order('cleric',{command:'Halt'});
 const view=t.player.view('rogue').observation.visible.local;assert(!view.weapons.includes('Shortbow'));
 assert(!t.player.view('cleric').observation.visible.local.spells.includes('Command'));
 playGiants(t,{until:12});clean(t);assert.equal(hist(t,'Command').length,0);assert.equal(hist(t,'Shortbow').filter(h=>h.actorId==='rogue').length,0);
});


test('a visible declared Magmin target takes paid damage and its actual death creates one burst',()=>{
 const t=run(1,['wizard',{target:'magmin-1'}]),bursts=hist(t,'Death Burst');assert(bursts.some(h=>h.id==='magmin-1'));
 const b=bursts.find(h=>h.id==='magmin-1');assert(b.raw>=2&&b.raw<=12);assert.equal(bursts.filter(h=>h.id===b.id).length,1);
 const kill=hist(t,'damage').find(h=>h.id===b.id&&h.before.hp>0&&h.after.hp===0);assert(kill&&kill.at===b.at);
 const paid=hist(t,'Magic Missile').find(h=>h.target===b.id);assert(paid);assert.equal(t.referee.registry.byId.get(b.id).actor.dead,true);
 assert(hist(t,'damage').filter(h=>h.cause===b.id).some(h=>h.parts.some(p=>p.type==='fire')));
});

test('live zero HP remains distinct from death and safe delivery; real death saves continue',()=>{
 const t=run(1),r=t.result();assert(r.state.pcs.some(p=>p.hp===0&&!p.dead));assert(r.coverage.material.some(g=>/Living incapacitated/.test(g.reason)));
 assert.equal(r.coverage.localResolved,false);assert.notEqual(r.objectives.party.allAtSafety,true);assert.equal(r.score,null);
 assert(hist(t,'death-save').some(h=>!h.before.dead&&!h.before.stable&&h.after.dead));
 for(const e of hist(t,'stable-recovery-scheduled')){assert(e.hours>=1&&e.hours<=4);assert.equal(e.due,e.at+e.hours*3600);}
 assert.throws(()=>t.player.wait(t.player.now()+3600),/Unbound ongoing/);
});

test('source rider loss halts with the same living mount present, rather than deleting it or declaring safety',()=>{
 const t=run(3),r=t.result();assert(r.coverage.material.some(g=>/Mounted rider\/mount loss/.test(g.reason)));
 assert.equal(r.state.npcs.filter(n=>n.kind==='Axe Beak').length,6);assert(r.state.npcs.some(n=>n.kind==='Axe Beak'&&n.hp>0));
 assert.equal(r.score,null);assert.notEqual(r.objectives.fragment.preserved,true);
 assert.throws(()=>t.player.wait(t.player.now()+6),/Unbound ongoing/);
});

test('wounded-giant boundary: a real paid hit reaches 81 and retreat occurs on actual giant turns',()=>{
 // Explicit boundary probe: preserve the printed maximum/identity, start the
 // current HP wounded. It is not a fresh 162-HP source outcome or a rate sample.
 const reference=run(COMPLETE),first=hist(reference,'damage').find(h=>h.id==='ildmane'&&h.amount>0);
 assert(first&&first.amount<81);const t=openGiants({seed:COMPLETE}),g=t.referee.registry.byId.get('ildmane');g.actor.hp=81+first.amount;
 playGiants(t,{until:80});clean(t);const hit=hist(t,'damage').find(h=>h.id==='ildmane'&&h.after.hp===81);assert(hit);
 const intent=hist(t,'giant-retreat-intent')[0];assert.equal(intent.at,hit.at);assert.equal(intent.trigger,'ildmane');
 const orders=hist(t,'giant-withdrawal-order');assert(orders.length);assert(orders.every(h=>h.at>=intent.at));
 assert.equal(g.m.hp,162);assert.equal(t.referee.registry.byId.get('ildmane'),g);
 for(const h of hist(t,'retreat-order-received'))assert.equal(h.channel,'declared prearranged visual withdrawal signal');
});

test('special NPC Giant Slayer adds actual two d6 to a paid weapon hit',()=>{
 let found=false;
 for(const seed of [1,2,3,4]){
  // Position boundary only: the default source run keeps the printed inn
  // travel. This probes the already-arrived NPC's weapon effect, not arrival.
  const t=openGiants({seed}),u=t.referee.registry.byId.get('urgala');u.xy=[70,60];t.player.enter();walk(t,6);clean(t);
  const hits=t.referee.registry.history.filter(h=>h.id==='urgala'&&h.giantSlayer&&h.hit);
  if(!hits.length)continue;
  for(const h of hits){assert.equal(h.extraDice.length,h.critical?4:2);assert(h.extraDice.every(n=>n>=1&&n<=6));assert.equal(h.raw,h.weaponDice.reduce((a,b)=>a+b,0)+h.extraDice.reduce((a,b)=>a+b,0)+h.flat);}
  found=true;break;
 }
 assert(found);
});


test('already-arrived caster boundary: Command pays a real slot and is consumed on the target next turn',()=>{
 for(const word of ['Halt','Drop']){
  let observed=false;
  for(const seed of [1,4,7]){
   const t=openGiants({seed});t.referee.registry.pcs[1].xy=[15,10];t.player.order('cleric',{command:word});
   const before=[...t.party.actors[1].actor.slots];playGiants(t,{until:24});clean(t);
   const cast=hist(t,'Command').find(h=>h.targets.some(q=>q.affected)),effect=hist(t,'command-next-turn').find(h=>h.word===word);
   if(!cast||!effect)continue;
   assert(t.party.actors[1].actor.slots.some((n,i)=>n<before[i]));assert(effect.at>=cast.at);assert.equal(effect.canAct,false);assert.equal(effect.incapacitated,false);assert.equal(effect.reactionsSuppressed,false);
   const target=t.referee.registry.byId.get(effect.targetId);assert.equal(target.e.stopped,0);
   if(word==='Drop')assert(hist(t,'npc-weapon-dropped').some(h=>h.id===effect.targetId&&h.at===effect.at));
   observed=true;break;
  }
  assert(observed,word+' actual source effect');
 }
});


function zeroWithTHPBurst(patient){
 const t=openGiants({seed:1}),pc=patient==='cleric',r=pc?t.referee.registry.pcs[1]:t.referee.registry.byId.get(patient),a=r.actor;
 // State boundary only: no claim that this scene grants THP or that the actor
 // arrived here for free. Original Actor/IO, printed max HP and paid damage stay.
 Object.assign(a,{hp:0,stable:true,temp:100,prone:true,successes:3,failures:0});r.xy=[-40,35];
 if(!pc){r.held=[];r.heldItems.clear();}
 t.referee.registry.pcs[0].xy=[-10,10];t.player.order('wizard',{target:'magmin-1'});
 t.player.enter();walk(t,6);clean(t);
 const hit=hist(t,'damage').find(h=>h.id===patient&&h.cause==='magmin-1');assert(hit&&hit.amount>0);
 assert(hist(t,'Magic Missile').some(h=>h.target==='magmin-1'));
 assert.equal(hit.after.temp,100-hit.amount);assert.equal(hit.after.hp,0);assert.equal(hit.after.stable,false);
 assert.equal(hit.after.successes,0);assert.equal(hit.after.failures,1);assert.equal(hit.after.prone,true);
 return {t,r,a,hit};
}

test('zero-HP PC takes a death failure through THP after an actual paid-spell Death Burst',()=>{
 const {t,a,hit}=zeroWithTHPBurst('cleric');assert(hit.amount<a.p.hp);assert.equal(hit.after.dead,false);
 assert.equal(t.day.party[1],a);assert.equal(t.party.actors[1].actor,a);
});

test('zero-HP NPCs use the same pre-THP damage threshold without changing printed maximum HP',()=>{
 const ordinary=zeroWithTHPBurst('darz');assert.equal(ordinary.r.m.hp,27);assert.equal(ordinary.hit.after.dead,false);
 const massive=zeroWithTHPBurst('civil-1');assert.equal(massive.r.m.hp,4);assert(massive.hit.amount>=4);assert.equal(massive.hit.after.dead,true);
});


function hiddenTraversal(kind){
 const t=openGiants({seed:1}),r=t.referee.registry,pc=r.pcs[3];let target,xy,width;
 if(kind==='incapacitated'){
  pc.xy=[-50,30];target=r.byId.get('axe-1');xy=[-67.5,-12.5];width=10;target.xy=[...xy];target.actor.incapacitated=true;
  r.byId.get('orc-1').xy=[-70,-15];assert.equal(target.actor.hp,19);
 }else{
  pc.xy=[-60,15];target=r.byId.get('ildmane');xy=[-70,-25];width=15;target.xy=[...xy];target.actor.prone=true;
  assert.equal(target.actor.hp,162);assert.equal(target.actor.incapacitated,false);
 }
 t.player.order('rogue',{goal:'withdraw'});
 assert(!t.player.view('rogue').observation.visible.local.foes.some(f=>f.id===target.id));
 t.player.enter();walk(t,1);clean(t);
 const m=hist(t,'movement-budget').find(h=>h.id==='rogue');assert(m);assert.equal(m.budget,60);assert.equal(m.disengage,true);
 const inside=p=>Math.abs(p[0]-xy[0])<(width+5)/2&&Math.abs(p[1]-xy[1])<(width+5)/2;
 const occupied=m.path.map(inside);assert(occupied.some(Boolean),'actual legal passage through the newly seen enemy space');
 const independentlyExpected=m.path.map(p=>inside(p)?10:5);
 assert.deepEqual(m.stepCosts,independentlyExpected);assert.equal(m.cost,independentlyExpected.reduce((a,b)=>a+b,0));
 assert(m.cost<=m.budget);assert(m.feet<60);assert(!inside(m.to));assert.equal(m.unresolved,false);
 // There was enough budget to take the costly steps and actually leave their
 // occupied stretch. Charging is required even for those affordable steps.
 let spent=0;for(let i=0;i<m.path.length;i++){assert(spent+m.stepCosts[i]<=60);spent+=m.stepCosts[i];}
 assert(hist(t,'movement-terrain-observed').some(h=>h.id==='rogue'&&h.observed.includes(target.id)&&h.actualCost===10&&h.plannedCost===5));
 assert(hist(t,'Cunning Action: Dash').some(h=>h.id==='rogue'));assert(hist(t,'Disengage').some(h=>h.actorId==='rogue'));
 return t;
}

test('actual newly observed incapacitated enemy-space steps consume movement without changing advance planning',()=>{
 // State/geometry boundary; this scene still does not grant the disabling effect.
 hiddenTraversal('incapacitated');
});

test('actual newly observed Huge enemy-space steps cost movement even when the enemy can still act',()=>{
 // Prone is only the explicit visibility boundary; passage is authorized by
 // the Medium/Huge size difference, not Incapacitated or a new control effect.
 hiddenTraversal('huge');
});


test('newly seen terrain cannot make the mover voluntarily spend its last movement inside another space',()=>{
 const t=openGiants({seed:1}),reg=t.referee.registry,rogue=reg.pcs[3],giant=reg.byId.get('ildmane');
 rogue.xy=[-60,15];giant.xy=[-70,-30];giant.actor.prone=true;t.player.order('rogue',{goal:'withdraw'});
 assert(!t.player.view('rogue').observation.visible.local.foes.some(f=>f.id==='ildmane'));
 t.player.enter();walk(t,1);clean(t);const m=hist(t,'movement-budget').find(h=>h.id==='rogue');assert(m);
 assert.equal(m.budget,60);assert.equal(m.cost,40);assert.equal(m.feet,40);assert.deepEqual(m.to,[-80,-25]);
 assert(m.path.every(p=>!(Math.abs(p[0]+70)<10&&Math.abs(p[1]+30)<10)));
 assert(hist(t,'movement-budget-stop').some(h=>h.id==='rogue'&&!h.insideOccupiedSpace&&/cannot leave/.test(h.reason)));
 assert.equal(m.unresolved,false);assert.equal(t.party.actors[3].actor.hp,38);
});
