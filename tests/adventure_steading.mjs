import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
const [dir,mode='quick']=process.argv.slice(2);assert(dir,'addressed edition argument required');
const load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
let lastCase=null;const {openSteading:constructSteading,playSteading}=await load('steading');const openSteading=q=>lastCase=constructSteading(q),{chooseSteading}=await load('steading_policy'),{EPOCH}=await load('steading_turns');
const binding=JSON.parse(readFileSync(`${dir}/adventure/steading-binding.json`));
const local=(t,id='wizard')=>t.player.view(id).observation.visible.local;
const clean=t=>assert.deepEqual(t.result().coverage.executionFaults,[]);
const advance=(t,to)=>{while(t.player.active()&&t.player.now()<to)t.player.wait(Math.min(to,t.player.now()+6));};
const sourceIds=t=>t.referee.registry.rows.filter(r=>r.force).map(r=>r.id).sort();
function finishDefault(t,{until=EPOCH+10800}={}){let explore=false,acquired=null;
 t.player.prepare();t.player.enter();while(t.player.active()&&t.player.now()<until){t.player.wait(Math.min(until,t.player.now()+6));
  if(!explore&&local(t).knowledge.haltedForces.length===2){explore=true;t.player.order('wizard',{goal:'explore'});}
  const map=t.referee.stock.inventory.inspect('d33-rift-map');if(!acquired&&map.holder==='wizard'){acquired={at:t.player.now(),point:[...t.referee.registry.byId.get('wizard').xy]};assert.equal(t.result().state.mapReceipt,null,'acquisition is not a camp receipt');}
 }return acquired;
}
const {makeGeometry,distance}=await load('steading_geometry');
function supplyPassages(t){
 const g=t.referee.registry,h=g.history,geo=makeGeometry(),carriers=g.rows.filter(r=>r.load);assert.equal(carriers.length,2);
 return carriers.map(r=>{
  const events=h.filter(e=>e.id===r.id),pick=events.find(e=>e.action==='pick up provisions'),assembled=events.find(e=>e.action==='assembly-arrived');assert.equal(pick.pounds,200);
  const audit={id:r.id,pick:pick.at,assembled:assembled.at,left:r.leftGateAt};
  for(const [gate,loaded] of [['hall-west-door',false],['store-door',false],['store-door',true],['foyer-west-door',true],['front-gate',true]]){
   const edge=geo.edges.find(e=>e.gate===gate),ms=events.filter(e=>e.action==='movement'&&e.edge===edge.id&&(loaded?e.load===r.load.id:e.load===null));assert(ms.length,`${r.id} missed ${gate} (loaded=${loaded})`);
   assert(ms.every(m=>m.open&&m.rate===2&&m.cost+1e-8>=2*m.feet));assert(Math.abs(ms.reduce((s,m)=>s+m.feet,0)-edge.length)<1e-6);
   assert(h.slice(0,h.indexOf(ms[0])).some(m=>m.action==='open-door'&&m.door===gate&&m.reach<=5+1e-8&&['free','main'].includes(m.channel)));
   if(gate==='foyer-west-door'){assert(ms[0].at>=pick.at&&ms.at(-1).at<=assembled.at);assert(distance(ms[0].from,geo.points[edge.a])<1e-6&&distance(ms.at(-1).to,geo.points[edge.b])<1e-6);audit.west=ms.map(m=>[m.at,m.feet,m.cost]);}
  }
  return audit;
 });
}
function relocatedMap(nearby){
 const t=openSteading({seed:1}),p=t.player,g=t.referee.registry,inv=t.referee.stock.inventory,id='d33-rift-map';let explore=false;
 p.prepare();p.enter();while(p.active()&&!g.status().mapOpened&&p.now()<14430){p.wait(p.now()+6);if(!explore&&local(t).knowledge.haltedForces.length===2){p.order('wizard',{goal:'explore'});explore=true;}}
 const opened=g.history.find(e=>e.action==='Mage Hand'&&e.interaction==='open unlocked cask');assert(opened);assert.equal(inv.inspect(id).holder,null);assert.deepEqual(g.ground.get(id),[-75,245,-30]);
 const pos=nearby?[-85,265,-30]:[600,-900,0];g.ground.set(id,pos); // referee input only, not a PC action
 const menu=()=>local(t).exploration.some(q=>q.kind==='hand-retrieve');assert.equal(menu(),nearby);advance(t,p.now()+6);
 if(!nearby){assert.equal(t.result().state.stopReason,'implementation-gap');assert.equal(inv.inspect(id).holder,null);assert.deepEqual(g.ground.get(id),pos);assert(!inv.history().some(e=>e.kind==='take'&&e.itemId===id));assert.equal(t.result().state.mapReceipt,null);clean(t);return {opened:opened.at,at:p.now(),gaps:t.result().coverage.material};}
 const approach=g.history.find(e=>e.action==='control Mage Hand'&&e.interaction==='approach');assert(approach&&approach.channel==='main'&&distance(approach.to,pos)<1e-8);assert(Math.abs(approach.feet-distance(approach.from,pos))<1e-8);assert.equal(inv.inspect(id).holder,null);
 const moved=[-88,262,-30];g.ground.set(id,moved);assert(menu());advance(t,p.now()+6);const trip=g.history.find(e=>e.itemId===id&&e.action==='control Mage Hand');assert.equal(inv.inspect(id).holder,'wizard');assert.deepEqual(trip.from,moved);assert.deepEqual(trip.handFrom,pos);assert(Math.abs(trip.feet-distance(pos,moved)-distance(moved,trip.to))<1e-8&&trip.feet<=30);assert.equal(trip.channel,'main');assert(trip.at>=approach.at+6);assert.equal(t.result().state.mapReceipt,null);clean(t);return {opened:opened.at,approach,trip};
}
const cases={
 displaced(){return relocatedMap(false);},nearby(){return relocatedMap(true);},
 quick(){
  const t=openSteading(),a=openSteading({variant:'asymmetric'}),b=openSteading({variant:'split'});
  const sameViews=()=>{for(const id of t.player.ids)for(const x of [a,b])assert.deepEqual(t.player.view(id),x.player.view(id),`${id} public view/menu at ${t.player.now()}`);};sameViews();
  const shield=t.referee.stock.inventory.inspect('cleric-shield');assert.equal(shield.sourceRef,'5etools-src/data/items-base.json#/baseitem/175');assert.deepEqual([shield.lb,shield.valueCp,shield.held,shield.shield,shield.retention],[6,1000,true,true,'secured-without-grip']);assert.equal(binding.spells.Shield.sourceRef,'5etools-src/data/spells/spells-xphb.json#/spell/304');
  assert.deepEqual(sourceIds(t),sourceIds(a));
  for(const r of t.referee.registry.rows.filter(r=>r.force)){const same=a.referee.registry.byId.get(r.id);assert.deepEqual(r.xy,same.xy);assert.equal(r.actor.hp,same.actor.hp);}
  assert.equal(t.referee.registry.rows.filter(r=>r.kind==='Dire Wolf').length,14);assert.equal(new Set(t.referee.registry.rows.map(r=>r.id)).size,30);
  assert.equal(a.referee.registry.rows.filter(r=>r.force===1&&r.kind==='Hill Giant').length,3);assert.equal(a.referee.registry.rows.filter(r=>r.load).length,2);
  assert.equal(binding.models['Hill Giant'].hp,105);assert.equal(binding.models.Ogre.hp,59);assert(binding.qualified[binding.picks[2]].invocations.known.length===7);
  const refs=t.party.actors.map(m=>[m.actor,m.io]);t.player.prepare();a.player.prepare();b.player.prepare();sameViews();assert.equal(t.player.now(),3630);assert.equal(t.referee.registry.gift.names.size,4);
  assert.equal(t.party.actors[0].actor.p.ac,16,'actual paid Mage Armor');assert(t.referee.stock.inventory.inspect('rogue-shortbow').held);
  for(let i=0;i<4;i++){assert.equal(t.party.actors[i].actor,refs[i][0]);assert.equal(t.party.actors[i].io,refs[i][1]);}
  for(const x of [t,a,b]){x.player.order('wizard',{goal:'explore'});x.player.enter();}const w=t.party.actors[0].actor,n=w.slots[1];for(const x of [t,a,b])advance(x,3636);sameViews();assert.equal(w.slots[1],n-1);assert(local(t).own.invisible,'self Invisibility erased by its own completion');for(const x of [t,a,b])advance(x,3768);sameViews();clean(t);
  const unapproved=openSteading({source:'unseen'});assert.throws(()=>unapproved.player.prepare(),/approved/);assert.equal(unapproved.result().score,null);assert.equal(unapproved.player.now(),0);
  return {checks:10,scope:'source roster, same initial public view, same Actor/IO, actual preparation/casting, no unapproved execution'};
 },
 complete(){
  const t=openSteading({seed:1}),actors=t.party.actors.map(m=>m.actor),ios=t.party.actors.map(m=>m.io),initial=actors.map(a=>({hp:a.hp,slots:[...a.slots]}));
  const acquired=finishDefault(t),r=t.result();clean(t);assert(r.coverage.localResolved,JSON.stringify({stop:r.state.stopReason,gaps:r.coverage.material,at:r.at}));
  assert(acquired&&r.state.mapReceipt.at>acquired.at);assert(r.state.forces.every(f=>f.halted&&!f.passed.length));assert.equal(r.state.mapReceipt.itemId,'d33-rift-map');
  assert.equal(t.referee.stock.inventory.inspect('d33-rift-map').holder,null,'Invisible carried map was not set down before reading');
  assert(t.referee.registry.history.some(h=>h.action==='present locator'&&h.holder===null));
  assert(!t.session.verificationHeader().positions.some(p=>p.id==='d33-rift-map'),'second custody ledger created');
  assert.throws(()=>t.session.position('d33-rift-map'),/unknown entity/);
  for(let i=0;i<4;i++){assert.equal(t.party.actors[i].actor,actors[i]);assert.equal(t.party.actors[i].io,ios[i]);}
  assert(actors.some((a,i)=>a.hp<initial[i].hp));assert(actors.some((a,i)=>a.slots.some((n,k)=>n<initial[i].slots[k])));
  const h=t.referee.registry.history;assert(h.some(x=>x.action==='control Mage Hand'&&x.itemId==='d33-rift-map'&&x.feet<=30&&x.pounds<=10));
  assert(h.some(x=>x.action==='Search wall'));assert(h.some(x=>x.action==='open-door'&&x.skill==='Athletics'&&x.dc===10));
  assert(h.some(x=>x.action==='light finite torch'&&x.channel==='bonus'));
  for(const m of h.filter(x=>x.action==='movement'||x.action==='forced-move')){assert(m.feet>=0&&m.cost+1e-8>=m.feet&&m.cost<=m.budget+1e-8);assert(Math.abs(Math.hypot(...m.to.map((n,k)=>n-m.from[k]))-m.feet)<1e-6,'physical segment and charged travelled prefix disagree');}
  for(const e of h.filter(x=>x.action==='open-door'))assert(e.reach<=5+1e-8,'remote door manipulation');
  const uses=new Set();for(const e of h.filter(x=>x.channel==='free'&&x.id)){const key=e.id+':'+e.at;assert(!uses.has(key),'free object interaction reset in the same real turn');uses.add(key);}
  assert.equal(r.score,null);return {supply:supplyPassages(t),scope:'one explicit local route, not rating',at:r.at,opened:h.find(e=>e.action==='Mage Hand').at,read:h.find(e=>e.action==='read acquired map').at,present:h.find(e=>e.action==='present locator').at,acquired,received:r.state.mapReceipt.at,actualWounds:actors.map(a=>a.hp),checks:14};
 },
 split(){
  const t=openSteading({seed:1,variant:'split'});finishDefault(t);const r=t.result();clean(t);const h=t.referee.registry.history;
  assert.deepEqual(sourceIds(t),['u11-hill-01','u11-hill-02','u11-hill-03','u11-hill-04','u11-ogre-01','u11-ogre-02','u11-ogre-03','u11-ogre-04']);
  assert(h.some(e=>e.action==='movement'&&e.id==='u11-hill-03'&&e.area==='yard'));
  assert(h.some(e=>e.action==='open-door'&&e.door==='yard-east-door'));
  assert.equal(r.state.npcs.filter(n=>n.kind==='Dire Wolf'&&!n.dead).length,14);
  assert(h.some(e=>e.action==='movement'&&e.id.startsWith('u22-dire-wolf')));
  assert.equal(r.state.forces[0].halted,true);assert.equal(r.state.forces[1].halted,false);assert(r.state.forces[1].passed.length,'front-watch policy inherited first-force interception across the independent east route');assert(r.state.pcs.every(p=>p.node!=='junction2'),'private world variant moved the party without an observed declaration');
  assert.equal(r.score,null);return {checks:6,localResolved:r.coverage.localResolved,stop:r.state.stopReason,gaps:r.coverage.material,at:r.at,forces:r.state.forces};
 },
 asymmetric(){const t=openSteading({seed:1,variant:'asymmetric'});finishDefault(t);const r=t.result();clean(t);
  assert.equal(t.referee.registry.rows.filter(r=>r.force===1&&r.kind==='Hill Giant').length,3);assert.equal(t.referee.registry.rows.filter(r=>r.force===2&&r.kind==='Ogre').length,3);
  assert.equal(t.referee.registry.rows.filter(r=>r.load).reduce((s,r)=>s+r.load.lb,0),400);assert.equal(r.score,null);
  assert(t.referee.registry.history.some(e=>e.action==='dispatch-authorized'&&e.force===1));assert(t.referee.registry.history.some(e=>e.action==='dispatch-authorized'&&e.force===2)||r.state.forces[0].passed.length||r.coverage.material.length);
  return {supply:supplyPassages(t),checks:6,localResolved:r.coverage.localResolved,stop:r.state.stopReason,gaps:r.coverage.material,at:r.at,forces:r.state.forces};
 },
 last_boundary(){const t=openSteading({seed:1});t.player.prepare();for(const id of t.player.ids)t.player.order(id,{main:'wait'});t.player.enter();advance(t,EPOCH+1200);clean(t);
  const r=t.result(),cross=t.referee.registry.history.find(h=>h.action==='passed-last-intercept');assert(cross);assert(cross.at<EPOCH+1200,'spatial passage falsely held open by the longest time');assert.equal(r.state.forces[0].halted,false);assert.equal(r.state.mapReceipt,null);assert.equal(r.score,null);return {checks:5,crossing:cross};
 },
 bridge15(){const t=openSteading({seed:1,variant:'short-bridge'});t.player.prepare();for(const id of t.player.ids)t.player.order(id,{main:'wait'});
  // Initial structural-state boundary. No PC destruction ability is claimed.
  t.referee.registry.doors.get('bridge').open=false;t.player.enter();advance(t,EPOCH+1200);clean(t);
  const h=t.referee.registry.history,jumps=h.filter(h=>h.action==='running Long Jump');assert(jumps.length,JSON.stringify(t.result().coverage.material));
  assert(jumps.every(j=>j.runup>=10&&j.gapFeet===15&&j.movement===15&&j.strength>=15));
  assert.equal(t.result().state.forces[0].halted,false);assert(h.some(h=>h.action==='passed-last-intercept')||t.result().coverage.material.length);return {checks:4,scope:'collapse state boundary; actual source movement, no automatic halt',jumps:jumps.map(j=>({id:j.id,at:j.at,runup:j.runup,feet:j.movement})),stop:t.result().state.stopReason,gaps:t.result().coverage.material};
 },
 information(){const t=openSteading({seed:1});t.player.prepare();t.player.enter();while(t.player.active()&&t.player.now()<EPOCH+900&&!local(t).foes.length)advance(t,t.player.now()+6);
  const v=local(t);assert(v.foes.length,'no actual observable target');const target=t.referee.registry.byId.get(v.foes[0].id),hp=target.actor.hp;assert(hp>1);
  target.actor.hp=hp-1;const next=local(t);assert.deepEqual(next,v);assert.deepEqual(chooseSteading(next),chooseSteading(v));assert(!Object.hasOwn(v.foes[0],'hp'));assert(!Object.hasOwn(v.foes[0],'maxHp'));clean(t);
  return {checks:4,scope:'explicit alive-HP counterfactual at the same clock; no state acquisition or continued outcome claimed',at:t.player.now()};
 },
 defeat(){const t=openSteading({seed:1});t.player.prepare();t.player.enter();advance(t,EPOCH+360);for(const id of t.player.ids)t.player.order(id,{main:'wait'});advance(t,EPOCH+1200);clean(t);
  const h=t.referee.registry.history,gifts=h.filter(e=>e.action==='Gift of the Protectors');assert.equal(gifts.length,1,'real once-per-creator-rest Gift');assert(h.some(e=>e.action==='damage'&&e.id===gifts[0].protected&&e.after.hp===1));
  assert(h.some(e=>e.action==='native death save resolved'));assert(h.some(e=>e.action==='damage'&&e.after.hp===0&&!e.after.dead),'zero HP was incorrectly collapsed into death');assert.equal(t.result().state.forces[0].halted,false);assert.equal(t.result().score,null);
  return {checks:6,scope:'explicit no-action combat policy, not a claim of unavoidable class failure',gift:gifts[0],deaths:t.result().state.pcs.filter(p=>p.dead).map(p=>p.id),stop:t.result().state.stopReason};
 },
 alarm(){const t=openSteading({seed:1});t.player.prepare();t.player.enter();while(t.player.active()&&t.player.now()<EPOCH+1200&&!local(t).knowledge.haltedForces.includes('force1'))advance(t,t.player.now()+6);
  assert(local(t).knowledge.haltedForces.includes('force1'));t.player.order('wizard',{goal:'explore'});
  while(t.player.active()&&t.player.now()<EPOCH+2400&&!local(t).foes.some(f=>f.sleepObserved))advance(t,t.player.now()+6);
  assert(local(t).foes.some(f=>f.sleepObserved),'no real gate approach');t.player.order('wizard',{goal:'hold',releaseConcentration:true,challenge:true});
  advance(t,t.player.now()+90);clean(t);const h=t.referee.registry.history,hit=h.find(e=>e.action==='guard-targeted'),relay=h.find(e=>e.action==='tower-received-guard-alarm'),strike=h.find(e=>e.action==='strike alarm hoop');
  assert(hit&&relay&&strike,JSON.stringify(t.result().coverage.material));assert(relay.at>=hit.at+6);assert(strike.at>=relay.at);
  const receipts=h.filter(e=>e.action==='alarm-received');assert.equal(receipts.length,4);assert(receipts.every(e=>e.secondRelease===Math.max(EPOCH+600,e.at)+18));
  assert(t.result().coverage.material.some(g=>g.reason.includes('upper-level alarm')),'unbound hall response was frozen safe');assert(!t.result().coverage.localResolved);
  return {checks:7,hitAt:hit.at,relayAt:relay.at,strikeAt:strike.at,recipients:receipts.map(e=>e.recipient),stop:t.result().state.stopReason};
 },
 control(){const t=openSteading({seed:1});t.player.prepare();t.player.order('wizard',{main:'pattern'});t.player.enter();let pattern=null;
  while(t.player.active()&&t.player.now()<EPOCH+900){advance(t,t.player.now()+6);pattern=t.referee.registry.history.find(h=>h.action==='Hypnotic Pattern'&&h.saves?.some(s=>!s.passed));if(pattern)break;}
  assert(pattern);const ids=pattern.saves.filter(s=>!s.passed).map(s=>s.target);assert.equal(t.result().state.forces[0].halted,false);
  t.player.order('wizard',{main:'wait',releaseConcentration:true});for(const id of ['cleric','warlock','rogue'])t.player.order(id,{main:'wait'});advance(t,t.player.now()+12);clean(t);
  assert(t.referee.registry.history.some(e=>e.action==='voluntary concentration end'&&e.spell==='Hypnotic Pattern'));assert(t.referee.registry.history.some(e=>e.action==='effect-ended'&&e.spell==='Hypnotic Pattern'));
  assert(ids.every(id=>!t.result().state.npcs.find(n=>n.id===id).stupor));assert.equal(t.result().state.forces[0].halted,false);return {checks:5,patternAt:pattern.at,at:t.player.now(),targets:ids};
 },
 payment(){const t=openSteading({seed:1});t.player.prepare();const a=t.party.actors[0].actor,spent=a.spent;a.slots.fill(0);t.player.order('wizard',{goal:'explore'});t.player.enter();advance(t,3642);clean(t);assert(a.slots.every(n=>n===0));assert.equal(a.spent,spent);assert(!local(t).own.invisible);assert(!t.referee.registry.history.some(h=>h.id==='wizard'&&h.action==='Invisibility'));return {checks:4,scope:'explicit current empty-slot boundary; no free cast or fabricated preparation'};},
 zero_arrow(){const t=openSteading({seed:1,arrowCount:0});t.player.prepare();for(const id of ['wizard','cleric','warlock'])t.player.order(id,{main:'wait'});t.player.enter();
  while(t.player.active()&&t.player.now()<EPOCH+900&&!t.referee.registry.history.some(h=>h.id==='rogue'&&h.action==='Rapier'))advance(t,t.player.now()+6);clean(t);
  assert.equal(t.referee.stock.arrows[3].receipts().length,0);assert.equal(t.referee.stock.inventory.inspect('camp-arrow-reserve').quantity,20);
  assert(t.referee.registry.history.some(h=>h.id==='rogue'&&h.action==='Rapier'&&h.hits.length));
  assert(t.referee.stock.inventory.history().some(h=>h.itemId==='rogue-rapier'&&h.kind==='hold'));
  return {scope:'zero ready arrows is unavailable, not an execution fault; actual own Rapier attack and source Attack-equipping',at:t.player.now()};
 },
 last_arrow(){const t=openSteading({seed:1,arrowCount:1});t.player.prepare();t.player.enter();while(t.player.active()&&t.player.now()<EPOCH+6600&&!t.referee.stock.arrows[3].receipts().length)advance(t,t.player.now()+6);
  const paid=t.referee.stock.arrows[3].receipts();assert.equal(paid.length,1);assert.equal(paid[0].before,1);assert.equal(paid[0].after,0);
  assert(t.referee.registry.history.some(h=>h.id==='rogue'&&h.action==='Shortbow'&&h.at===paid[0].at&&h.hits.length===1));assert.equal(t.referee.stock.inventory.inspect('camp-arrow-reserve').quantity,19);clean(t);
  const v=local(t,'rogue');assert(!v.weapons.includes('Shortbow'));assert(v.weapons.includes('Rapier'));assert.equal(t.referee.stock.arrows[3].view().quantity,0);
  return {checks:7,paid:paid[0],scope:'last arrow completed an actual attack; remaining pack stays physically at camp'};
 }
};
assert(cases[mode],`unknown test mode ${mode}`);const started=Date.now();let proof;try{proof=cases[mode]();}catch(error){if(process.env.DND5R_STEADING_PROOF&&lastCase)writeFileSync(process.env.DND5R_STEADING_PROOF+'.failed.json',JSON.stringify({address:dir,mode,result:lastCase.result(),history:lastCase.referee.registry.history}));throw error;}console.log(JSON.stringify({mode,...proof,elapsedMs:Date.now()-started}));
if(process.env.DND5R_STEADING_PROOF)writeFileSync(process.env.DND5R_STEADING_PROOF,JSON.stringify({address:dir,mode,...proof},null,2));
