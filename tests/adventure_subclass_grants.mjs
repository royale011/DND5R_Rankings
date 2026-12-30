import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const dir=process.argv[2], packet=JSON.parse(readFileSync(`${dir}/packet.json`));
const load=name=>import(pathToFileURL(`${dir}/adventure/${name}.mjs`));
const {openParty}=await load('party_source'), {Actor,Dice}=await load('native');
const {createCastingInventory,bindWizardBookCustody}=await load('casting_inventory');
const {createInformationState,createInformationResolver}=await load('information');
const {RestAuthority}=await load('rest');

// Project fixture: one physical stock and clock, not assumed book starting gear.
const fixture='project-fixture:subclass-party';
const picks=Object.keys(packet.selections);
const exact=(identity,level)=>`${identity}/XPHB:${level}:0:0:0:0`;
const idByPick=new Map(picks.map((pick,i)=>[pick,`member-${i}`]));
const funded=idByPick.get(exact('Warlock/Celestial Patron',5));
const trick=idByPick.get(exact('Cleric/Trickery Domain',5));
const illusion=idByPick.get(exact('Wizard/Illusionist',6));
const dragon=idByPick.get(exact('Sorcerer/Draconic Sorcery',3));
const diviner=idByPick.get(exact('Wizard/Diviner',10));
const wizard=thisId=>packet.selections[picks[Number(thisId.split('-')[1])]].profile.cls==='Wizard';
const material=(id,holder,cp,componentText)=>({id,holder,kind:'material',valueCp:cp,componentText,sourceRef:fixture});
let now=0;
const clock=()=>now;
const inventory=createCastingInventory({actors:[...idByPick.values(),'unfunded-celestial','unfunded-illusion'].map(id=>({id,hands:2,canSpeak:true,sourceRef:fixture})),
  clock,locate:()=> 'camp',withinReach:()=>true,accepts:()=>false,items:[
    ...[...idByPick.values(),'unfunded-celestial','unfunded-illusion'].map(holder=>({id:`pouch-${holder}`,kind:'component-pouch',holder,sourceRef:fixture})),
    ...[...idByPick.values()].filter(wizard).map(owner=>({id:`book-${owner}`,owner,kind:'spellbook',holder:owner,sourceRef:fixture})),
    material('revivify-diamond',funded,30000,'a diamond worth 300+ GP, which the spell consumes'),
    material('dust',trick,2500,'a pinch of diamond dust worth 25+ GP, which the spell consumes'),
    material('acorn',illusion,20000,'a feather, tuft of fur, and fish tail inside a gilded acorn worth 200+ GP'),
    material('orb-diamond',dragon,5000,'a diamond worth 50+ GP'),
  ]});
const members=[...idByPick].map(([pick,id])=>({id,pick}));
members.push({id:'unfunded-celestial',pick:exact('Warlock/Celestial Patron',5)},
  {id:'unfunded-illusion',pick:exact('Wizard/Illusionist',6)});
for(const m of members)Object.assign(m,{lastLongRestFinished:null,inventory:inventory.forActor(m.id)});
const config={clock,dice:new Dice(410),createInformationState,
  bindInformation:state=>createInformationResolver({state,adapters:{now:clock}})};
assert.throws(()=>openParty({...config,members:[members[0],members[0]]}),/duplicate actor/);
assert.throws(()=>openParty({...config,members:[{...members[0],grants:[{resource:'Wish'}]}]}),/foreign grant/);
const party=openParty({...config,members}), {rests}=party;
assert.ok(rests instanceof RestAuthority);
assert.equal(party.attestSources().rankEligible,false);
const byId=new Map(party.actors.map(a=>[a.id,a]));
const find=(identity,l)=>byId.get(idByPick.get(exact(identity,l)));
const rows=(a,basis)=>a.sourceInventory.filter(g=>g.basis===basis);
const row=(a,basis,n)=>rows(a,basis).find(g=>g.resource===n);
const request=(g,route,rank)=>{assert.ok(g,`missing source row for ${route}`);return {claim:{grantId:g.grantId,spell:g.resource,route,rank}};};
const query=(a,r)=>{
  const before=a.io.snapshot(), qs=a.io.enumerate(r,before).map(q=>({...q,expectedVersion:before.version}));
  assert.deepEqual(a.io.snapshot(),before,'query never pays');return qs;
};
function cast(a,g,route,rank=null){
  const r=request(g,route,rank), q=query(a,r)[0];
  assert.ok(q,`${a.identity} ${a.access().level}: no ${route} for ${g.resource}`);
  const before=a.actor.slots.slice();
  assert.equal(a.io.commit(r,q),true);
  assert.equal(a.io.commit(r,q),false,'same receipt cannot pay twice');
  assert.deepEqual(a.actor.slots,before.map((n,i)=>n-Number(q.cost.slotRank===i+1)));
  assert.equal(q.cost.ruleRef.sourceId,g.ruleRef.sourceId);
  return q.cost;
}
const deny=(a,g,route='slot',rank=null)=>assert.deepEqual(query(a,request(g,route,rank)),[]);
const group=party.actors.map(a=>a.actor);
assert.equal(new Set(group).size,members.length);
assert.equal(new Set(party.actors.map(a=>a.io)).size,members.length);
for(const [i,a] of party.actors.entries()){
  const s=packet.selections[members[i].pick];
  assert.ok(a.actor instanceof Actor);
  assert.equal(a.actor.w,group[0].w);
  assert.equal(a.actor.p.short,s.profile.short);
  assert.deepEqual(a.actor.slots,s.profile.slots);
  const gs=a.sourceInventory.filter(g=>g.grantId);
  assert.equal(new Set(gs.map(g=>g.grantId)).size,gs.length);
  if(!s.subclass || !s.subclassGrantEvidence || !s.accessSha256)continue;
  if(a.access().level===2){
    assert.equal(a.subclass.active,false);
    assert.deepEqual(rows(a,'subclass-always'),[]);
    assert.deepEqual(rows(a,'subclass-cantrip'),[]);
    assert.deepEqual(a.subclass.features,[]);
    const [basis,n,rank]={Cleric:['class-list','Healing Word',1],Warlock:['paid-selection','Armor of Agathys',1],
      Wizard:['spellbook','Magic Missile',1],Sorcerer:['paid-selection','Magic Missile',1]}[a.baseClass];
    cast(a,row(a,basis,n),'slot',rank);
  }else{
    assert.equal(a.subclass.active,true);
    assert.ok(a.subclass.features.every(f=>f.level<=s.level && f.parentRef));
    for(const g of gs.filter(g=>g.evidence?.uidRef)){
      if(g.families.length)assert.equal(g.printRef.name,g.resource);
      assert.equal(g.sourceRef.path,g.evidence.uidRef.path);
      assert.ok(g.evidence.unlockedAt<=s.level);
    }
  }
}

const light4=find('Cleric/Light Domain',4), light5=find('Cleric/Light Domain',5);
assert.equal(rows(light4,'subclass-always').length,4);
assert.equal(rows(light5,'subclass-always').length,6);
assert.ok(!row(light4,'subclass-always','Fireball'));
const fireball=row(light5,'subclass-always','Fireball');
assert.equal(fireball.evidence.unlockedAt,5);
deny(light4,fireball);deny(light5,fireball,'slot',2);
const sameMember=byId.get(idByPick.get('Cleric/Light Domain/XPHB:5:1:1:1:0'));
deny(sameMember,fireball);
const fr=request(fireball,'slot',3), ticket=query(light5,fr)[0];
assert.ok(ticket);
assert.equal(light5.io.commit(fr,{...ticket,cost:{...ticket.cost,slotRank:1}}),false);
const oldShort=light5.actor.p.short;
light5.actor.p.short='Trickery';assert.equal(light5.io.commit(fr,ticket),false);light5.actor.p.short=oldShort;
cast(light5,fireball,'slot',3);
const trickery=byId.get(trick), war=find('Cleric/War Domain',7);
const cost=cast(trickery,row(trickery,'subclass-always','Nondetection'),'slot',3);
assert.equal(cost.cast.components.materials[0].minCp,2500);
assert.equal(inventory.inspect('dust').alive,false);
assert.deepEqual(rows(war,'subclass-always').map(g=>g.evidence.unlockedAt),[3,3,3,3,5,5,7,7]);
assert.equal(cast(war,row(war,'subclass-always','Fire Shield'),'slot',4).slotRank,4);
deny(war,row(war,'subclass-always','Spiritual Weapon'),'free');

const arch=find('Warlock/Archfey Patron',3), cel3=find('Warlock/Celestial Patron',3), cel4=find('Warlock/Celestial Patron',4), cel5=byId.get(funded);
const misty=row(arch,'subclass-always','Misty Step');
deny(arch,misty,'free');
assert.equal(cast(arch,misty,'slot',2).channel,'bonus');
assert.equal(arch.actor.bonus,false);
assert.equal(row(cel3,'subclass-cantrip','Light').evidence.unlockedAt,3);
assert.equal(cast(cel3,row(cel3,'subclass-cantrip','Light'),'cantrip').slotRank,null);
assert.equal(cast(cel3,row(cel3,'subclass-cantrip','Sacred Flame'),'cantrip').slotRank,null);
assert.ok(!row(cel4,'subclass-always','Revivify'));
const revival=row(cel5,'subclass-always','Revivify'), unfunded=byId.get('unfunded-celestial');
const sameRevival=row(unfunded,'subclass-always','Revivify');
assert.equal(revival.canonicalGrantId,sameRevival.canonicalGrantId);
assert.notEqual(revival.grantId,sameRevival.grantId);
deny(unfunded,revival);deny(unfunded,sameRevival);
const poorBefore=unfunded.actor.slots.slice(), revivalCost=cast(cel5,revival,'slot',3);
assert.ok(revivalCost.cast.components.materials[0].consumed);
assert.equal(revivalCost.cast.components.materials[0].minCp,30000);
assert.deepEqual(unfunded.actor.slots,poorBefore);
assert.equal(inventory.inspect('revivify-diamond').alive,false);
assert.ok(inventory.history().some(e=>e.kind==='consumed-materials'&&e.actorId===cel5.id&&e.items[0].itemId==='revivify-diamond'));
const goo9=find('Warlock/Great Old One Patron',9), goo10=find('Warlock/Great Old One Patron',10);
assert.ok(!row(goo9,'subclass-always','Hex'));
const hex=row(goo10,'subclass-always','Hex'), paidHex=row(goo10,'paid-selection','Hex');
assert.equal(hex.evidence.unlockedAt,10);
assert.equal(hex.ruleRef.name,'Eldritch Hex');
assert.ok(goo10.access().alwaysPrepared.includes('Hex')&&goo10.access().fixedPrepared.includes('Hex'));
assert.ok(goo10.occupancy.selectedPositions.includes('Hex'));
deny(goo10,hex,'free');
const paidReq=request(paidHex,'slot',5), paidTicket=query(goo10,paidReq)[0];assert.ok(paidTicket);
assert.equal(goo10.io.commit(request(hex,'slot',5),paidTicket),false,'cannot substitute another authorization');
cast(goo10,hex,'slot',5);
deny(goo10,paidHex,'slot',5);
assert.equal(cast(goo9,row(goo9,'paid-selection','Hex'),'slot',5).ruleRef.name,'Pact Magic');

const abj9=find('Wizard/Abjurer',9), abj10=find('Wizard/Abjurer',10), div=byId.get(diviner);
const ill5=find('Wizard/Illusionist',5), ill6=byId.get(illusion);
assert.ok(!row(abj9,'subclass-unresolved','Dispel Magic'));
cast(abj9,row(abj9,'spellbook','Dispel Magic'),'slot',3);
for(const n of ['Dispel Magic','Counterspell'])deny(abj10,row(abj10,'subclass-unresolved',n));
cast(abj10,row(abj10,'spellbook','Magic Missile'),'slot',1);
deny(div,row(div,'subclass-unresolved','See Invisibility'),'free');
assert.ok(!div.access().longBook.includes('Levitate'));
deny(div,row(div,'elective','Levitate'));
cast(div,row(div,'spellbook','Magic Missile'),'slot',1);
assert.ok(!row(ill5,'subclass-always','Summon Beast'));
assert.equal(rows(ill6,'subclass-always').length,2);
const beast=row(ill6,'subclass-always','Summon Beast'), unfundedIll=byId.get('unfunded-illusion');
assert.equal(beast.evidence.unlockedAt,6);
deny(unfundedIll,row(unfundedIll,'subclass-always','Summon Beast'));
deny(ill6,beast,'free');deny(ill6,row(ill6,'subclass-always','Summon Fey'));
deny(ill6,row(ill6,'elective','Minor Illusion'),'cantrip');
assert.equal(cast(ill6,beast,'slot',2).cast.components.materials[0].minCp,20000);
assert.equal(inventory.inspect('acorn').quantity,1);

const aberrant=find('Sorcerer/Aberrant Sorcery',6), clockwork=find('Sorcerer/Clockwork Sorcery',3), draconic=byId.get(dragon);
const mind=row(aberrant,'subclass-cantrip','Mind Sliver'), sending=row(aberrant,'subclass-always','Sending');
assert.equal(mind.evidence.unlockedAt,3);
assert.equal(sending.evidence.unlockedAt,5);
assert.ok(!row(find('Sorcerer/Aberrant Sorcery',3),'subclass-always','Sending'));
deny(aberrant,mind,'slot');deny(aberrant,sending,'sorcery-points');
cast(aberrant,mind,'cantrip');cast(aberrant,sending,'slot',3);
const alarm=cast(clockwork,row(clockwork,'subclass-always','Alarm'),'ritual');
assert.equal(alarm.cast.timing.extraSeconds,600);
assert.equal(alarm.duration,660);
assert.equal(alarm.slotRank,null);
const orb=cast(draconic,row(draconic,'subclass-always','Chromatic Orb'),'slot',1);
assert.equal(orb.cast.components.materials[0].minCp,5000);
assert.equal(inventory.inspect('orb-diamond').quantity,1);
for(const a of [aberrant,clockwork,draconic,arch,goo10]){
  assert.equal(a.access().fixedPrepared.length,a.occupancy.paidLearned);
  assert.deepEqual(a.access().ordinaryPrepared,[]);
}

for(const a of party.actors.filter(a=>a.actor.p.cls==='Wizard' && a.id!=='unfunded-illusion'))
  bindWizardBookCustody({actor:a.actor,inventory:inventory.forActor(a.id),bookId:`book-${a.id}`,contains:n=>a.access().longBook.includes(n)});
const ritual=row(div,'wizard-ritual','Detect Magic');
assert.ok(!div.access().ordinaryPrepared.includes('Detect Magic'));
assert.equal(cast(div,ritual,'ritual').cast.timing.extraSeconds,600);

function complete(actors,kind){
  for(const a of actors){rests.begin(a.id,kind);assert.equal(rests.finish(a.id).status,'unfinished');}
  now+=kind==='short'?3600:8*3600;
  return actors.map(a=>{
    const handle=rests.finish(a.id).recovery, r=rests.apply(handle);
    assert.equal(r.status,'applied');assert.equal(r.event.actorId,a.id);
    assert.equal(r.event.recoveryEvidence.method,'Actor.rest');
    assert.throws(()=>rests.apply(handle),/already attempted/);
    return r.event;
  });
}
const [clericShort,,divinerShort]=complete([light5,cel5,div],'short');
assert.equal(light5.actor.slots[2],light5.actor.p.slots[2]-1);
assert.deepEqual(cel5.actor.slots,cel5.actor.p.slots);
deny(cel5,revival); // slot recovered; consumed diamond did not.
assert.throws(()=>light5.prepare(clericShort,light5.access().ordinaryPrepared),/no reviewed preparation window/);
const current=div.access().ordinaryPrepared, added=div.access().shortBook.find(n=>!current.includes(n));
assert.ok(added);
assert.throws(()=>div.prepare({...divinerShort},current),/completed rest/);
assert.throws(()=>div.prepare(divinerShort,[...current.slice(1),'Levitate']),/invalid represented/);
div.prepare(divinerShort,[...current.slice(1),added]);
assert.ok(div.actor.prepared.has(added));
assert.throws(()=>div.prepare(divinerShort,current),/completed rest/);
const [clericLong,sorcererLong]=complete([light5,aberrant],'long');
assert.deepEqual(light5.actor.slots,light5.actor.p.slots);
assert.deepEqual(aberrant.actor.slots,aberrant.actor.p.slots);
assert.throws(()=>aberrant.prepare(sorcererLong,aberrant.access().fixedPrepared),/no reviewed preparation window/);
assert.throws(()=>light5.prepare(sorcererLong,light5.access().ordinaryPrepared),/completed rest/);
assert.throws(()=>rests.begin(light5.id,'long'),/16 hours/);
const old=light5.access().ordinaryPrepared, add=rows(light5,'class-list').find(g=>!light5.access().prepared.includes(g.resource)).resource;
assert.throws(()=>light5.prepare(clericLong,[...old.slice(1),'Fireball']),/invalid represented/);
light5.prepare(clericLong,[...old.slice(1),add]);
assert.ok(light5.actor.prepared.has(add)&&light5.actor.prepared.has('Fireball'));
const gaps=[...party.gaps].map(JSON.parse);
for(const [actorId,reason] of [[abj10.id,'Spell Breaker'],[div.id,'Third Eye'],[ill6.id,'Improved Illusions']])
  assert.ok(gaps.some(g=>g.actorId===actorId&&g.reason.includes(reason)),reason);
for(const [i,a] of party.actors.entries())assert.equal(a.actor,group[i]);
