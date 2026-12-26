import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const {openWorkshopExit}=await import(pathToFileURL(resolve(process.argv[2],'workshop_exit.mjs')));
const names=['wizard','cleric','warlock','rogue'];
const positions={wizard:'13',cleric:'11c',warlock:'13',rogue:'13'};
const CS='5etools-src/data/spells/spells-xphb.json#/spell/79';
const mage='Trobriand',shell='ordinary-shell';
const dagger={id:'knife',holder:'rogue',held:true,kind:'plain',uid:'Dagger|XPHB',sourceRef:'5etools-src/data/items-base.json#/baseitem/49'};
const open=(options={})=>openWorkshopExit({entry:'outer-and-secret-door-reached',interrupts:'no-pending-hostile-reaction',seed:2,positions,...options});
const actor=(s,id)=>s.party.actors.find(a=>a.id===id).actor;
const find=(s,id,adapterId,predicate=()=>true)=>s.player.view(id).attempts.find(d=>d.adapterId===adapterId&&predicate(d));
const ticket=(s,id,adapterId,predicate)=>{
  const d=find(s,id,adapterId,predicate);assert(d,`${id} has no ${adapterId}`);
  const [q]=s.quotes(id,d);assert(q);return q;
};
const act=(s,id,adapterId,predicate)=>s.commit(ticket(s,id,adapterId,predicate));
const dispel=(s,id,rank)=>act(s,id,'dispel-pillar',d=>d.rank===rank);
const door=s=>act(s,'wizard','courier-door',d=>d.rank===4);
const walk=(s,id)=>{for(let n=0;find(s,id,'withdraw-walk');n++){assert(n<2);act(s,id,'withdraw-walk');}};
const spell=(s,name,rank,target,where=()=>true)=>{
  const d=s.result().next.choices.find(a=>a.spell===name&&a.rank===rank&&a.target===target&&where(a));assert(d,name);s.gm.advance(d);
  return s.result().turnLog.filter(x=>x.type==='mage-spell').at(-1);
};
const good=s=>{
  const r=s.result();assert.deepEqual(r.faults,[]);assert.equal(r.complete,false);assert.equal(r.rankEligible,false);assert.equal(r.formalScore,null);
};
let n=0;
function test(name,fn){fn();console.log(`ok ${++n} ${name}`);}
function finish(s,pc){
  for(let i=0;i<=30;i++){
    const turn=s.result().next;
    if(turn.kind==='ended')return s.result();
    if(turn.kind==='pc-window'){s.begin(turn.id);pc(turn.id,turn.round);s.end();}
    else {assert(['pc-skipped','enemy-turn'].includes(turn.kind),turn.kind);s.gm.advance();}
  }
  assert.fail('initiative failed to reach end');
}

test('notified shell reaction: failed native Con save consumes only the enemy slot and wastes the PC main',()=>{
  const s=open();s.enter();s.begin('wizard');
  const q=ticket(s,'wizard','dispel-pillar',d=>d.rank===9),a=actor(s,'wizard'),before=a.slots.slice();
  assert.equal(q.timing,'completion');const id=s.commit(q);let r=s.result();
  assert.deepEqual(r.payments,[]);assert.deepEqual(a.slots,before);assert.equal(r.next.kind,'reaction');
  const d=r.next.decision;
  assert.deepEqual([d.form,d.room,d.feet,d.caster,d.ref,d.actionId],['shell','13',30,'wizard',CS,id]);
  assert.throws(()=>s.gm.resolveCounterspell('foreign',3),/matching/);
  assert.throws(()=>s.gm.resolveCounterspell(id,2),/eligible/);assert.throws(()=>s.gm.advance(),/referee/);
  assert.throws(()=>s.end(),/pending/);assert.deepEqual(s.player.view('wizard').attempts,[]);
  s.gm.resolveCounterspell(id,4);r=s.result();const [out]=r.reactions;
  assert.equal(out.status,'countered');assert.deepEqual(out.save,{face:15,modifier:a.p.save[2],dc:20,success:false});
  assert.deepEqual(a.slots,before);assert(!a.slotTurn);assert(!find(s,'wizard','dispel-pillar'));assert.throws(()=>s.commit(q));
  assert.deepEqual(r.checks,[]);assert.equal(r.world.spirit,'shell');assert.equal(r.world.mage.slots[3],2);
  assert.deepEqual(r.payments.map(p=>[p.actor,p.cost.slotRank,p.cost.printRef]),[[mage,4,CS]]);
  const events=s.audit(),pay=events.find(e=>e.actionId===out.counterAction&&e.type==='payment');
  const stopped=events.find(e=>e.actionId===id&&e.type==='interruption');
  assert.equal(stopped.triggerRef,CS);assert.equal(pay.opportunity.id,`counter:${id}`);
  assert.equal(events.some(e=>e.actionId===id&&e.type==='completion'),false);
  assert.throws(()=>s.gm.resolveCounterspell(id,4),/matching/);s.end();good(s);
});

test('shell save succeeds: Dispel pays its exact slot; same reaction epoch and slots follow spirit; no second owner',()=>{
  const s=open({seed:4,courierLane:true,positions:{wizard:'11c',cleric:'13',warlock:'13',rogue:'11c'},
    initiative:['cleric','wizard','warlock',mage,shell,'rogue']});
  s.enter();s.begin('cleric');const a=actor(s,'cleric'),before=a.slots[2];
  const id=dispel(s,'cleric',3);s.gm.resolveCounterspell(id,3);let r=s.result();
  assert.equal(r.reactions[0].status,'save-succeeded');assert.equal(r.reactions[0].save.dc,20);
  assert.equal(a.slots[2],before-1);assert(a.slotTurn);assert.equal(r.checks[0].success,true);
  assert.equal(r.world.shell.spellOwner,null);assert.equal(r.world.body.spellOwner,mage);assert.equal(r.world.mage.slots[2],2);
  assert.equal(r.world.mage.reactionUsed,true);assert.equal(r.world.mage.ownRound,-1);
  s.end();s.begin('wizard');door(s);assert.equal(s.result().positions.wizard,'13');assert.equal(s.result().reactions.length,1);s.end();
  s.begin('warlock');dispel(s,'warlock',5);assert.equal(s.result().reactions.length,1);s.end();
  r=s.result();assert.equal(r.world.mage.ownRound,0);assert.equal(r.world.mage.reactionUsed,false);
  assert.equal(r.next.id,mage);assert(r.next.choices.some(d=>d.spell==='Blight'&&d.target==='rogue'));
  assert(!r.next.choices.some(d=>d.target==='warlock'));good(s);
});

test('awake archmage sees V-only Door: fail, save and decline are distinct notified transactions',()=>{
  for(const mode of ['stop','save','decline']){
    const s=open({seed:mode==='stop'?1:2,courierLane:true,positions:{...positions,wizard:'11c'}});
    s.gm.force(20);s.enter();s.begin('wizard');const a=actor(s,'wizard'),before=a.slots[3],id=door(s);
    const {decision}=s.result().next;assert.deepEqual([decision.form,decision.room,decision.feet,decision.ref],['body','11c',5,CS]);
    assert.equal(s.result().positions.wizard,'11c');assert.equal(a.slots[3],before);
    if(mode==='decline')s.gm.declineCounterspell(id);else s.gm.resolveCounterspell(id,3);
    const r=s.result();assert.equal(r.reactions[0].status,({stop:'countered',save:'save-succeeded',decline:'declined'})[mode]);
    assert.equal(r.reactions[0].save?.dc,mode==='decline'?undefined:17);
    assert.equal(a.slots[3],before-Number(mode!=='stop'));assert.equal(r.positions.wizard,mode==='stop'?'11c':'13');
    assert.equal(r.payments.filter(p=>p.actor===mage).length,Number(mode!=='decline'));
    assert.equal(r.world.shell.spellOwner,null);assert.equal(r.world.mage.reactionUsed,mode!=='decline');s.end();good(s);
  }
});

test('negative eligibility: walls, sight, distance, slots, spent reaction and incapacitation; 60 feet is inclusive',()=>{
  const ranks=[3,3,3,4,4,4,5,5,5,6,7,8,9];
  const spent={spell:'counterspell',rank:3,turn:{round:0,owner:'other',ownRound:-1}};
  for(const mode of ['wall','sight','range','slots','spent','unable','edge']){
    const body=mode==='wall'||mode==='unable';
    const s=open({shellStartFeet:mode==='range'?65:mode==='edge'?60:30,blockedSight:mode==='sight'?{'13':['wizard']}:{},
      enemy:{control:mode==='unable'?{kind:'incapacitated',until:60}:null,
        enemyHistory:mode==='spent'?[spent]:mode==='slots'?ranks.map((rank,i)=>({rank,spell:'fireball',turn:{round:i-ranks.length,owner:mage,ownRound:i-ranks.length}})):[]},
      positions:mode==='unable'?{...positions,wizard:'11c'}:positions,courierLane:mode==='unable'});
    if(body)s.gm.force(20);s.enter();s.begin('wizard');const id=mode==='unable'?door(s):dispel(s,'wizard',3);
    if(mode==='edge'){assert.equal(s.result().next.decision.feet,60);s.gm.declineCounterspell(id);}
    else{assert.equal(s.result().reactions.length,0,mode);assert.equal(s.result().payments.length,1,mode);}
    s.end();good(s);
  }
});

test('both enemies actually act, then four physical arrivals and an independently slain mage',()=>{
  const s=open({positions:{...positions,rogue:'11c'},enemy:{bodyHp:1},items:[dagger]});
  s.begin('wizard');act(s,'wizard','prior-dispel-self',d=>d.rank===6);s.end();s.enter();
  const a=actor(s,'wizard'),slot6=a.slots[5];s.begin('wizard');s.gm.declineCounterspell(dispel(s,'wizard',3));walk(s,'wizard');
  assert.equal(s.result().positions.wizard,'passage-13');assert(!find(s,'wizard','withdraw-walk'));assert(!find(s,'wizard','withdraw-dash'));s.end();
  const magic=spell(s,'Blight',4,'cleric');
  assert.equal(magic.room,'11c');assert.equal(magic.effect.faces.length,8);assert.equal(magic.effect.targets[0].save.dc,17);
  assert.equal(actor(s,'cleric').hp,magic.effect.targets[0].after.hp);assert(magic.effect.targets[0].after.hp<magic.effect.targets[0].before.hp);
  s.gm.advance({move:'Sword',target:'warlock'});
  const iron=s.result().turnLog.find(e=>e.actor===shell&&e.attacks?.length);
  assert.deepEqual([iron.room,iron.from,iron.feet,iron.attacks.length],['13',30,5,2]);
  assert.equal(iron.attacks.at(-1).damage?.after.hp??iron.attacks[0].damage?.after.hp??actor(s,'warlock').p.hp,actor(s,'warlock').hp);
  s.begin('cleric');act(s,'cleric','withdraw-disengage');walk(s,'cleric');s.end();
  s.begin('warlock');act(s,'warlock','withdraw-dash');walk(s,'warlock');s.end();
  s.begin('rogue');const attack=act(s,'rogue','dagger-body');walk(s,'rogue');s.end();
  const r=finish(s,id=>walk(s,id));
  assert.equal(r.next.reason,'withdrawn');assert.equal(r.withdrawal.all,true);
  assert.equal(r.withdrawal.end,r.entryAt+6);assert.equal(r.withdrawal.deadline,r.entryAt+30);
  assert.deepEqual(r.withdrawal.arrivals.map(x=>x.id).sort(),names.slice().sort());
  for(const {id,at,actionId} of r.withdrawal.arrivals){
    assert.equal(r.positions[id],'retreat-safe');assert(at<r.withdrawal.deadline);
    assert(s.audit().some(e=>e.actionId===actionId&&e.type==='world'&&e.effects[0].ids[0]===id&&e.effects[0].mode==='movement'));
  }
  assert.deepEqual([r.mageThreat.room,r.mageThreat.hp,r.mageThreat.reason,r.mageThreat.freedom],['11c',0,'body-dead','prevented']);
  assert(r.world.events.some(e=>e.kind==='body-hit'&&e.actionId===attack));assert.equal(r.world.shell.hp,210);
  assert.equal(r.withdrawal.workshopDisabledAt,r.entryAt);
  assert(r.turnLog.some(e=>e.type==='opportunity-attack'&&e.enemy===shell&&e.id==='warlock'));
  assert(!r.turnLog.some(e=>e.type==='opportunity-attack'&&e.enemy===mage));assert.equal(a.slots[5],slot6);
  assert(s.audit().some(e=>e.actionId===magic.id&&e.type==='payment'&&e.payment.cost.grantRef.endsWith('#/monster/93')));good(s);
});

test('actual speed-zero until next mage turn, then blocked last member, deadline at +30 and awake threat',()=>{
  const s=open({lockedPassages:['11c']});s.enter();s.begin('wizard');s.gm.declineCounterspell(dispel(s,'wizard',3));walk(s,'wizard');s.end();
  const effect=spell(s,'Power Word Stun',8,'cleric');assert.equal(effect.effect.hp,actor(s,'cleric').p.hp);assert(effect.effect.hp>150);
  assert.equal(effect.effect.condition,'speed-zero');assert.equal(s.result().world.mage.slots[7],0);s.gm.advance();
  s.begin('cleric');assert(!find(s,'cleric','withdraw-walk'));assert(!find(s,'cleric','withdraw-dash'));s.end();
  const r=finish(s,id=>{if(find(s,id,'withdraw-dash'))act(s,id,'withdraw-dash');walk(s,id);});
  assert.equal(r.at,r.entryAt+30);assert.equal(r.next.reason,'deadline');assert.equal(r.withdrawal.all,false);
  assert.deepEqual(r.withdrawal.arrivals.map(x=>x.id).sort(),['rogue','warlock','wizard']);
  assert.equal(r.positions.cleric,'passage-11c');assert.equal(r.mageThreat.freedom,'free');assert.equal(r.mageThreat.reason,'awake');
  assert.equal(r.world.body.spellOwner,mage);assert.equal(r.world.shell.spellOwner,null);assert.deepEqual(r.speedZero,[]);
  assert.equal(r.withdrawal.workshopDisabledAt,r.entryAt);assert.throws(()=>s.begin('cleric'));assert.throws(()=>s.gm.advance());good(s);
});

test('exclusive deadline checks control at that instant; merely waiting does not move anybody',()=>{
  for(const until of [30,31]){
    const s=open({enemy:{control:{kind:'incapacitated',until}}});s.gm.force(20);s.enter();
    const r=finish(s,(id,round)=>{
      if(id==='cleric'&&round!==4)return;
      if(id!=='cleric'&&find(s,id,'withdraw-dash'))act(s,id,'withdraw-dash');walk(s,id);
    });
    assert.equal(r.at,30);assert.equal(r.positions.cleric,'passage-11c');assert.equal(r.withdrawal.arrivals.length,3);
    assert.equal(r.mageThreat.freedom,until===30?'free':'prevented');assert.equal(r.mageThreat.at,30);good(s);
  }
});

test('original Chain Lightning resolves distinct targets and Power Word Kill uses 2024 high-HP damage',()=>{
  const s=open({positions:{wizard:'11c',cleric:'11c',warlock:'13',rogue:'13'}});s.gm.force(20);s.enter();s.begin('wizard');s.end();
  const before=s.result().payments.length;
  assert.throws(()=>s.gm.advance({spell:'Chain Lightning',target:'wizard',rank:6,targets:['wizard','warlock']}),/unavailable/);
  assert.equal(s.result().payments.length,before);
  const chain=spell(s,'Chain Lightning',6,'wizard',x=>x.targets.length===2);
  assert.deepEqual(chain.effect.targets.map(x=>x.id),['wizard','cleric']);assert.equal(chain.effect.faces.length,10);
  assert.equal(s.result().world.mage.slots[5],0);assert(s.result().uncoveredSpells.includes('forcecage'));good(s);
  const p=open();p.gm.force(20);p.enter();p.begin('wizard');p.end();
  assert(actor(p,'cleric').hp>100);
  const kill=spell(p,'Power Word Kill',9,'cleric');assert.equal(kill.effect.faces.length,12);
  assert.equal(kill.effect.damage.after.hp,actor(p,'cleric').hp);assert(actor(p,'cleric').hp<actor(p,'cleric').p.hp);
  assert.equal(p.result().world.mage.slots[8],0);good(p);
});

test('Fireball hits local PCs and the body with MM spell resistance; poison breath has its own recharge',()=>{
  const s=open({positions:{...positions,rogue:'11c'}});s.enter();s.begin('wizard');s.gm.declineCounterspell(dispel(s,'wizard',3));s.end();
  const {effect}=spell(s,'Fireball',3,'cleric');
  assert.deepEqual(effect.targets.map(x=>x.id),['cleric','rogue',mage]);assert.equal(effect.faces.length,8);
  const self=effect.targets.at(-1);assert.equal(self.save.faces.length,2);
  assert.equal(self.amount,Math.floor(effect.total/(self.save.success?4:2)));assert.equal(s.result().world.body.hp,99-self.amount);
  s.gm.advance({move:'Poison Breath',targets:['wizard','warlock']});
  const breath=s.result().turnLog.find(e=>e.actor===shell).attacks[0];
  assert.equal(breath.faces.length,10);assert(breath.targets.every(t=>t.save.dc===19));assert.equal(s.result().payments.length,2);
  for(const id of ['cleric','warlock','rogue','wizard']){s.begin(id);s.end();}
  spell(s,'Fire Bolt',0,'cleric');
  const r=s.result(),recharge=r.turnLog.find(e=>e.type==='breath-recharge');
  assert.equal(recharge.ready,recharge.face>=5);assert.equal(recharge.at,r.entryAt+6);
  assert.equal(r.next.choices.some(x=>x.move==='Poison Breath'),recharge.ready);assert.equal(r.payments.length,2);good(s);
});
console.log(`${n} cold child scenarios; no adventuring-day score`);
