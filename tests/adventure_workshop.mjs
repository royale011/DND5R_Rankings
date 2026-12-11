import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const root=pathToFileURL(process.argv[2]+'/');
const {openWorkshop}=await import(new URL('workshop.mjs',root));
const {chooseDispel,followup}=await import(new URL('workshop_policy.mjs',root));
const positions={wizard:'13',cleric:'13',warlock:'11c',rogue:'11c'};
const open=(extra={})=>openWorkshop({seed:1,entry:'outer-and-secret-door-reached',interrupts:'no-pending-hostile-reaction',positions,windows:['wizard'],...extra});
const view=(s,id)=>s.player.view(id);
const act=(s,id,d)=>{assert(d);const [q]=s.quotes(id,d);assert(q);return s.commit(q);};
const body=(s,id)=>s.party.actors.find(m=>m.id===id).actor;
const find=(s,id,name,test=()=>true)=>view(s,id).attempts.find(d=>d.adapterId===name&&test(d));
const earlier=(s,id,rank)=>{s.begin(id);act(s,id,find(s,id,'prior-dispel-self',d=>d.rank===rank));s.end();};
const good=s=>{assert.deepEqual(s.result().faults,[]);assert.equal(s.result().formalScore,null);assert.equal(s.result().rankEligible,false);};
const ids=['pillar-west','pillar-east','pillar-south'];
const history=thisRound=>[{rank:6,spell:'chain lightning',thisRound}];
let n=0;const test=(label,fn)=>{fn();console.log('ok',++n,label);};
// No changes to the old inputs. Every continuation below requires the actual
// new stop for THIS paid action. Never decline in the PC chooser or in act().
function decline(s,id,form){const r=s.result(),d=r.next.decision;
  assert.equal(r.next.kind,'material-gap');assert.equal(r.phase,'reaction');
  assert.deepEqual([d.id,d.kind,d.form,d.actionId,d.status],['Trobriand','Counterspell',form,id,'pending']);
  assert.equal(r.payments.at(-1).id,id);assert(!r.steps.some(x=>x.actionId===id));assert(!r.checks.some(x=>x.actionId===id));
  assert.throws(()=>s.end(),/pending/);assert.throws(()=>s.gm.declineCounterspell(id+'-other'));
  const before=r.world.mage;s.gm.declineCounterspell(id);assert.throws(()=>s.gm.declineCounterspell(id));
  const after=s.result().world.mage;assert.deepEqual(after.slots,before.slots);assert.equal(after.reactionUsed,before.reactionUsed);
}

test('prior real own payment; shell opportunity, then actual DC19 success on same action; uninjured shell still next',()=>{
  const s=open({seed:2,enemy:{mageTurnCompleted:true,enemyHistory:history(true)}}),m=s.party.actors[0],a=m.actor,io=m.io,before=a.slots.slice();
  const members=s.party.actors.map(m=>[m.actor,m.io,s.inventory.forActor(m.id)]);
  earlier(s,'wizard',6);assert.equal(a.slots[5],before[5]-1);s.enter();s.gm.harmBody(27);
  assert.deepEqual(s.result().world.pillars.map(p=>[p.id,p.ac,p.hp,p.threshold,p.immune]),ids.map(id=>[id,17,80,10,['poison','psychic']]));
  const pre=s.result().world;assert.equal(pre.body.unconscious,true);assert.equal(pre.events.at(-1).perceivedBySpirit,false);
  s.begin('wizard');const d=chooseDispel(view(s,'wizard')),id=act(s,'wizard',d);
  const stop=s.result();assert.equal(stop.at,6);assert.deepEqual(stop.checks,[]);assert.deepEqual(stop.world,pre);assert(a.slotTurn);assert.equal(a.slots[2],before[2]-1);
  decline(s,id,'shell');s.end();const r=s.result(),w=r.world;
  assert.deepEqual(r.checks,[{actionId:id,at:6,actor:'wizard',rank:3,target:ids[0],dc:19,face:15,modifier:5,success:true,total:20}]);
  assert.deepEqual(w.pillars.map(p=>[p.state,p.until]),[['stopped',66],['active',null],['active',null]]);
  assert.equal(w.spirit,'body');assert.equal(w.body.hp,72);assert.equal(w.body.unconscious,false);assert.equal(w.body.profile,'Archmage');assert.equal(w.body.ac,12);
  assert.deepEqual(w.body.precast,[]);assert.deepEqual(w.body.resist,['damage from spells']);assert.equal(w.mage.dc,17);assert.equal(w.mage.attack,9);
  assert.equal(w.mage.slots[5],0);assert.deepEqual(w.mage.slots,pre.mage.slots);assert.deepEqual(w.mage.book,pre.mage.book);
  assert.equal(w.mage.mainUsed,true);assert.equal(w.enemies[0].canUseCastAction,false);assert.equal(w.enemies[0].initiative,pre.enemies[0].initiative);
  assert.equal(w.shell.spellOwner,null);assert.equal(w.shell.profile,'Iron Golem');assert.equal(w.shell.hp,210);assert.equal(w.shell.ac,20);
  assert.equal(w.events.at(-1).kind,'expelled');assert.equal(w.events.at(-1).actionId,id);assert.equal(w.events.at(-1).at,r.checks[0].at);
  assert.equal(a.slots[2],before[2]-1);assert.equal(a.slots[5],before[5]-1);assert.equal(m.io,io);
  for(const [i,row] of s.party.actors.entries()){assert.equal(row.actor,members[i][0]);assert.equal(row.io,members[i][1]);assert.equal(s.inventory.forActor(row.id),members[i][2]);}
  assert.equal(r.payments.length,2);assert(r.payments.every(x=>x.accepted));assert.deepEqual(r.payments.map(p=>[p.at,p.actor,p.cost.slotRank]),[[0,'wizard',6],[6,'wizard',3]]);
  assert.equal(r.next.kind,'material-gap');assert.equal(r.next.decision.id,'ordinary-shell');assert.throws(()=>s.advanceTimer(60));assert.throws(()=>s.begin('cleric'));good(s);
  console.log('trace',JSON.stringify({check:r.checks[0],mageSlots:w.mage.slots,bodyHp:w.body.hp,shellHp:w.shell.hp,next:r.next.decision.id}));
});

test('ninth-level paid failure, no suppression/refund or retry; legal second operator takes over after separate GM decision',()=>{
  const s=open({windows:['wizard','cleric'],enemy:{enemyHistory:history(false)}});s.enter();s.begin('wizard');
  const a=body(s,'wizard'),slot=a.slots[8],d=find(s,'wizard','dispel-pillar',d=>d.rank===9&&d.target===ids[1]),q=s.quotes('wizard',d)[0];decline(s,s.commit(q),'shell');
  let r=s.result();assert.equal(a.slots[8],slot-1);assert.equal(r.checks[0].face,3);assert.equal(r.checks[0].success,false);assert.equal(r.world.spirit,'shell');assert(r.world.pillars.every(p=>p.state==='active'));
  assert.equal(r.world.body.unconscious,true);assert.equal(r.world.mage.dc,20);assert.equal(a.slotTurn,true);assert.deepEqual(view(s,'wizard').attempts,[]);assert.throws(()=>s.commit(q));s.end();
  s.begin('cleric');const c=body(s,'cleric'),before=c.slots[2];decline(s,act(s,'cleric',find(s,'cleric','dispel-pillar',d=>d.rank===3&&d.target===ids[2])),'shell');s.end();r=s.result();
  assert.equal(c.slots[2],before-1);assert.equal(r.checks[1].total,19);assert(r.checks[1].success);assert.equal(r.world.pillars[2].state,'stopped');assert.equal(r.world.mage.slots[5],0);
  assert.equal(r.next.decision.id,'Trobriand');assert.equal(r.next.decision.zone,'11c');assert.equal(r.next.decision.canUseCastAction,true);assert.equal(r.payments.length,2);good(s);
});

test('sole inventory: changed hand invalidates old ticket; V/S without free hand, wrong room and no preparation give no charge',()=>{
  const loc={...positions,warlock:'13',wizard:'11c',rogue:'13'},items=[1,2].map(i=>({id:'tool'+i,kind:'plain',holder:'warlock',held:i===1,hands:1,sourceRef:'conditional:equipment'}));
  const s=open({windows:['wizard','rogue','warlock'],positions:loc,items});s.enter();
  for(const id of ['wizard','rogue']){s.begin(id);assert.equal(chooseDispel(view(s,id)),null);s.end();}
  s.begin('warlock');const q=s.quotes('warlock',chooseDispel(view(s,'warlock')))[0],a=body(s,'warlock'),before=a.slots.slice();
  assert.equal(q.cost.slotRank,5);act(s,'warlock',find(s,'warlock','inventory:hold',d=>d.itemId==='tool2'));
  assert.equal(s.inventory.forActor('warlock').read().freeHand,false);assert.throws(()=>s.commit(q),/stale quote/);assert.equal(chooseDispel(view(s,'warlock')),null);
  assert.deepEqual(a.slots,before);assert.equal(s.result().payments.length,0);assert.deepEqual(s.result().checks,[]);s.end();good(s);
});

test('same Warlock genuinely depletes pact slots before entry; no replenishment, rank invention or forced class pair',()=>{
  const s=open({windows:['warlock','cleric'],positions:{...positions,wizard:'11c',warlock:'13'}}),a=body(s,'warlock');assert.equal(a.slots[4],4);
  for(let i=0;i<4;i++)earlier(s,'warlock',5);s.enter();s.begin('warlock');assert.equal(a.slots[4],0);assert.equal(chooseDispel(view(s,'warlock')),null);s.end();
  assert.equal(s.result().payments.length,4);s.begin('cleric');decline(s,act(s,'cleric',chooseDispel(view(s,'cleric'))),'shell');s.end();assert.equal(a.slots[4],0);assert.equal(s.result().payments.length,5);good(s);
});

test('paired hidden bodies: identical first views/declarations. Two separate real opportunities on live branch; solo Door and local speech',()=>{
  const trajectories=[];
  for(const hp of [99,0]){const s=open({seed:2,windows:['cleric','wizard'],positions:{wizard:'11c',cleric:'13',warlock:'13',rogue:'11c'},enemy:{bodyHp:hp},courierLane:true});
    s.enter();s.begin('cleric');const initial=view(s,'cleric'),chosen=chooseDispel(initial);assert.equal(followup(initial),'request local account');decline(s,act(s,'cleric',chosen),'shell');s.end();
    const after=view(s,'cleric');assert.equal(followup(after),'request local account');assert.equal(s.result().world.spirit,hp?'body':'nowhere');
    s.begin('wizard');assert(!find(s,'wizard','report',d=>d.to==='cleric'));const before=body(s,'wizard').slots[3];const id=act(s,'wizard',find(s,'wizard','courier-door',d=>d.rank===4));
    if(hp){assert.equal(s.result().positions.wizard,'11c');assert.deepEqual(s.result().messages,[]);assert.equal(body(s,'wizard').slots[3],before-1);decline(s,id,'body');}
    assert.equal(body(s,'wizard').slots[3],before-1);assert.equal(s.result().positions.wizard,'13');assert.equal(followup(view(s,'cleric')),'request local account');
    const f=view(s,'wizard').observation.facts.filter(f=>f.subject==='slab-body').at(-1);act(s,'wizard',find(s,'wizard','report',d=>d.to==='cleric'&&d.factId===f.id));s.end();
    assert.equal(followup(view(s,'cleric')),hp?'warn of awake caster':'report ruined vessel');assert.equal(followup(view(s,'warlock')),'request local account');
    assert.equal(s.result().messages.length,1);assert.equal(s.result().payments.length,2);trajectories.push({initial,chosen,after});good(s);
  }
  assert.deepEqual(trajectories[0],trajectories[1]);
});

test('one timer-only fixture: +59 inactive, +60 active; no repossession, no duplicated spirit, expired control retires',()=>{
  const s=open({seed:2,timerFixture:'no-hostile-schedule',enemy:{control:{kind:'incapacitated',until:60}}});s.enter();s.begin('wizard');decline(s,act(s,'wizard',chooseDispel(view(s,'wizard'))),'shell');s.end();
  assert.equal(s.result().world.status,'awake-incapacitated');assert.equal(s.result().next.kind,'mechanism-only');s.advanceTimer(59);let w=s.result().world;
  assert.equal(w.pillars[0].state,'stopped');assert.equal(w.status,'awake-incapacitated');s.advanceTimer(1);w=s.result().world;assert.equal(w.pillars[0].state,'active');
  assert.equal(w.spirit,'body');assert.equal(w.shell.spellOwner,null);assert.equal(w.status,'awake-action-capable');assert.equal(w.events.filter(e=>e.kind==='expelled').length,1);good(s);
});

test('GM controls: simultaneously stop all three; restrained is not spell incapacitation, copy is not a second mage',()=>{
  const s=open({enemy:{control:{kind:'restrained',until:40},enemyHistory:history(false)}});s.enter();s.gm.simultaneous(ids);s.gm.simultaneous([ids[1]]);const w=s.result().world;
  assert(w.pillars.every(p=>p.state==='stopped'));assert.equal(w.events.filter(e=>e.kind==='expelled').length,1);assert.equal(w.status,'awake-action-capable');assert.equal(w.body.control.kind,'restrained');assert(w.enemies[0].canUseCastAction);assert.equal(w.mage.slots[5],0);good(s);
});

test('GM resolved physical packets: AC miss, immune, 9 ignored, 10 intact damage, 0 permanently destroys just the original pillar',()=>{
  const s=open({timerFixture:'no-hostile-schedule'});s.enter();
  const strike=(total,damage,type)=>s.gm.strike(ids[1],{total,damage,type,natural:12});strike(16,20,'piercing');strike(17,80,'psychic');strike(17,80,'poison');strike(17,9,'slashing');
  assert.equal(s.result().world.pillars[1].hp,80);strike(17,10,'slashing');assert.equal(s.result().world.pillars[1].hp,70);strike(17,70,'bludgeoning');
  assert.deepEqual(s.result().world.pillars.map(p=>p.hp),[80,0,80]);assert.equal(s.result().world.events.at(-1).reason,'pillar-destroyed');
  s.begin('wizard');assert(!find(s,'wizard','dispel-pillar',d=>d.target===ids[1]));s.end();s.advanceTimer(60);assert.equal(s.result().world.pillars[1].state,'destroyed');assert.equal(s.result().payments.length,0);good(s);
});

test('real physical player action: actual held Dagger, adjacent intact object, actual Dex/proficiency/critical dice; not a GM shell/body kill',()=>{
  const s=open({seed:3,windows:['rogue'],positions:{...positions,rogue:'13'},adjacent:{rogue:ids[1]},items:[{id:'one-dagger',kind:'plain',uid:'Dagger|XPHB',sourceRef:'5etools-src/data/items-base.json#/baseitem/49',holder:'rogue',held:true}]});
  s.enter();s.begin('rogue');const attempts=view(s,'rogue').attempts.filter(d=>d.adapterId==='dagger-pillar');assert.deepEqual(attempts,[{adapterId:'dagger-pillar',item:'one-dagger',target:ids[1]}]);
  const id=act(s,'rogue',attempts[0]);assert(!find(s,'rogue','dagger-pillar'));s.end();const r=s.result(),e=r.world.events.find(e=>e.actionId===id),info=r.steps[0].information[0];
  assert.equal(e.natural,20);assert.equal(e.total,31);assert.equal(info.diceFaces.length,2);assert.equal(e.damage,5+info.diceFaces.reduce((a,b)=>a+b));assert.equal(e.loss,e.damage>=10?e.damage:0);assert.equal(r.world.pillars[1].hp,80-e.loss);assert.equal(r.payments.length,0);good(s);
});

test('GM full Large footprint, including touching and straddling failure; no actual Telekinesis asserted',()=>{
  const s=open();s.enter();for(const feet of [5,10,15]){s.gm.force(feet);assert.equal(s.result().world.spirit,'shell');assert.equal(s.result().world.events.at(-1).outside,false);}
  s.gm.force(20);const w=s.result().world;assert.equal(w.shell.zone,'corridor');assert.equal(w.spirit,'body');assert.equal(w.shell.profile,'Iron Golem');assert.equal(w.events.at(-1).reason,'whole-shell-outside');good(s);
});

test('GM shell destruction returns to live wounded body; destroyed vessel alone does not depose caster; no return if vessel gone',()=>{
  for(const hp of [35,0]){const s=open({enemy:{bodyHp:35}});s.enter();if(!hp)s.gm.harmBody(35);
    assert.equal(s.result().world.status,'possessing');s.gm.destroyShell();const w=s.result().world;assert.equal(w.body.hp,hp);assert.equal(w.shell.profile,'destroyed');assert.equal(w.shell.hp,0);
    assert.equal(w.status,hp?'awake-action-capable':'dead-no-vessel');assert.equal(w.enemies.length,hp?1:0);assert.equal(w.events.at(-1).reason,'shell-destroyed');good(s);}
});

test('no simulated approach or default reaction waiver, no extra initiative refresh',()=>{
  assert.throws(()=>open({entry:null}),/arrival/);assert.throws(()=>open({interrupts:null}),/Counterspell/);assert.throws(()=>open({windows:['wizard','wizard']}));
  const s=open({seed:2,enemy:{enemyHistory:history(true),mageTurnCompleted:false}});s.enter();s.begin('wizard');decline(s,act(s,'wizard',chooseDispel(view(s,'wizard'))),'shell');s.end();
  assert.equal(s.result().next.decision.id,'Trobriand');assert.equal(s.result().next.decision.canUseCastAction,false);good(s);
});

const reaction={spell:'counterspell',rank:3,turn:{round:0,owner:'rogue',ownRound:-1}};
const fireball={spell:'fireball',rank:3,thisRound:true};
test('old ambiguous reaction refuses; explicit off-turn reaction and own-turn Fireball inherit different budgets and the actual slot',()=>{
  assert.throws(()=>open({enemy:{enemyHistory:[{rank:3,spell:'counterspell',thisRound:true}]}}),/requires global turn/);
  const projections=[],costs=[];
  for(const row of [fireball,reaction]){const react=row===reaction,s=open({seed:2,enemy:{mageTurnCompleted:false,enemyHistory:[row]}});
    s.enter();s.begin('wizard');const v=view(s,'wizard'),d=chooseDispel(v),[q]=s.quotes('wizard',d);projections.push(v);costs.push(q.cost);
    const id=s.commit(q);if(!react)decline(s,id,'shell');s.end();const r=s.result(),m=r.world.mage,e=r.world.events[0];
    assert.deepEqual([e.channel,e.turn.owner,e.rank,m.slots[2],m.mainUsed,m.reactionUsed,r.next.decision.canUseCastAction],
      [react?'reaction':'main',react?'rogue':'Trobriand',3,2,!react,react,react]);
    assert.equal(r.world.spirit,'body');assert.equal(r.reactions.length,Number(!react));good(s);
  }assert.deepEqual(...projections);assert.deepEqual(...costs);
  assert.throws(()=>open({enemy:{enemyHistory:[reaction,reaction]}}));
  assert.throws(()=>open({enemy:{enemyHistory:[reaction,{...reaction,turn:{...reaction.turn,owner:'other'}}]}}));
  assert.throws(()=>open({enemy:{enemyHistory:[{...reaction,spell:'haste'}]}}),/unbound/);
  const up={...reaction,rank:4},s=open({enemy:{enemyHistory:[up,fireball],mageTurnCompleted:true}});const m=s.result().world.mage;
  assert.deepEqual([m.slots[3],m.slots[2],m.mainUsed,m.reactionUsed],[2,2,true,false]);
});
const shield={id:'worn-shield',holder:'cleric',held:true,kind:'plain',shield:true,uid:'Shield|XPHB',sourceRef:'5etools-src/data/items-base.json#/baseitem/175'};
const other={id:'held-other',holder:'cleric',held:true,kind:'plain',sourceRef:'conditional:mundane-equipment'};
const gear=(s,name,item)=>find(s,'cleric','inventory:'+name,d=>d.itemId===item);
test('original equipped shield: Utilize main doffs in place; only a subsequent free interaction stows; no second main',()=>{
  const s=open({seed:2,windows:['cleric'],items:[shield,other]});s.enter();s.begin('cleric');const inv=s.inventory.forActor('cleric');
  assert(inv.read().usingShield);assert(!inv.read().freeHand);assert(!gear(s,'stow',shield.id));assert(!chooseDispel(view(s,'cleric')));
  const [q]=s.quotes('cleric',gear(s,'doff-shield',shield.id));assert.equal(q.channel,'main');s.commit(q);
  assert(!inv.read().usingShield);assert(!inv.read().freeHand);assert(s.inventory.inspect(shield.id).held);assert.throws(()=>s.commit(q));
  act(s,'cleric',gear(s,'stow',shield.id));assert(inv.read().freeHand);assert(!s.inventory.inspect(shield.id).held);assert(!gear(s,'hold',shield.id));assert(!chooseDispel(view(s,'cleric')));
  s.end();const r=s.result();assert.deepEqual(r.steps.map(x=>x.channel),['main','free']);assert.equal(r.world.spirit,'shell');assert.equal(r.payments.length,0);good(s);
});
test('loose shield / ordinary off-hand stow: still free, genuinely enables same-turn paid Dispel',()=>{
  for(const loose of [true,false]){const s=open({seed:2,windows:['cleric'],items:[{...shield,equipped:!loose},other]});s.enter();s.begin('cleric');
    const inv=s.inventory.forActor('cleric');assert.equal(inv.read().usingShield,!loose);
    act(s,'cleric',gear(s,'stow',loose?shield.id:other.id));assert(inv.read().freeHand);assert.equal(inv.read().usingShield,!loose);
    const stale=loose?null:s.quotes('cleric',gear(s,'doff-shield',shield.id))[0];
    decline(s,act(s,'cleric',chooseDispel(view(s,'cleric'))),'shell');if(stale)assert.throws(()=>s.commit(stale));s.end();
    const r=s.result();assert.deepEqual(r.steps.map(x=>x.channel),['free','main']);assert.equal(r.world.spirit,'body');assert.equal(r.payments.length,1);good(s);
  }
});
test('original forced endpoint: newly awake sees V-only Door; incapacitated, spent or unable to see do not interrupt',()=>{
  for(const mode of ['awake','incapacitated','used','unseen']){const s=open({positions:{wizard:'11c',cleric:'13',warlock:'13',rogue:'11c'},courierLane:true,
    enemy:{control:mode==='incapacitated'?{kind:'incapacitated',until:60}:null,enemyHistory:mode==='used'?[reaction]:[]},blockedSight:mode==='unseen'?{'11c':['wizard']}:{}});
    s.enter();s.gm.force(20);s.begin('wizard');const a=body(s,'wizard'),before=a.slots[3],d=find(s,'wizard','courier-door',d=>d.rank===4),[q]=s.quotes('wizard',d);
    assert.throws(()=>s.gm.declineCounterspell('a1'));assert.equal(s.result().payments.length,0);assert.equal(q.cost.cast.components.somatic,false);
    s.commit(q);const r=s.result();assert.equal(a.slots[3],before-1);assert(a.slotTurn);assert.equal(r.payments.length,1);assert.throws(()=>s.commit(q));
    if(mode==='awake'){assert.equal(r.phase,'reaction');assert.deepEqual([r.next.decision.form,r.next.decision.room,r.next.decision.feet],['body','11c',5]);assert.equal(r.positions.wizard,'11c');assert.equal(r.steps.length,0);assert.throws(()=>s.end());assert.throws(()=>s.gm.force(20));assert.deepEqual(view(s,'wizard').attempts,[]);}
    else{assert.equal(r.reactions.length,0);assert.equal(r.world.mage.reactionUsed,mode==='used');assert.equal(r.positions.wizard,'13');s.end();}good(s);
  }
});
console.log(`${n} local workshop checks; no whole-day score`);
