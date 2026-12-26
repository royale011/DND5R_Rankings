import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const [dir,...picks]=JSON.parse(readFileSync(process.argv[2]));
const load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const {openParty}=await load('party_source'),{Actor,Dice}=await load('native');
const {createInformationState,createInformationResolver}=await load('information');
const {RestAuthority}=await load('rest');
const packet=JSON.parse(readFileSync(`${dir}/packet.json`));
let now=0,revision=0,book=true,components=true,consumed=0;
const members=picks.map((pick,i)=>({id:'member-'+i,pick,lastLongRestFinished:null,
  ...(pick.startsWith('Cleric/')&&pick.includes(':20:')&&{interventionHistory:{remainingLongRests:0,evidence:'explicit test history'}}),
  inventory:{read:()=>({revision,book,components}),readableBook:()=>book,
    allows:(_n,c)=>components||!c.materials.length,
    spend:(r,pay)=>{if(r.expectedRevision!==revision||!components||!pay())return false;revision++;consumed++;return true;}}}));
const config={clock:()=>now,dice:new Dice(394),createInformationState,
  bindInformation:state=>createInformationResolver({state,adapters:{now:()=>now}})};
assert.throws(()=>openParty({...config,members:[{...members[0],pick:'Evoker:2:0:0:0:0'}]}),/missing selection/);
assert.throws(()=>openParty({...config,members:[{...members[0],grants:[]}]}),/foreign grant/);
const party=openParty({...config,members});
const rests=party.rests;
assert.ok(rests instanceof RestAuthority);
assert.equal(party.attestSources().complete,false);
assert.equal(party.attestSources().rankEligible,false);
const refs=party.actors.map(a=>a.actor);
const find=(cls,lv)=>party.actors.find(a=>a.baseClass===cls&&a.access().level===lv);
const from=(a,basis,n)=>a.sourceInventory.find(g=>g.basis===basis&&g.resource===n);
const rows=(a,basis)=>a.sourceInventory.filter(g=>g.basis===basis);
const request=(g,route)=>{assert.ok(g,'missing source grant for '+route);return {claim:{grantId:g.grantId,spell:g.resource,route}};};
function quotes(a,r){
  const s=a.io.snapshot(),result=a.io.enumerate(r,s);
  assert.deepEqual(a.io.snapshot(),s,'quotation must not cast or pay');
  return result.map(q=>({...q,expectedVersion:s.version}));
}
function pay(a,g,route,rank){
  const request_=request(g,route),q=quotes(a,request_).find(q=>rank==null||q.cost.rank===rank);
  assert.ok(q,`${a.identity} ${a.access().level}: no ${route} for ${g.resource}`);
  assert.equal(a.io.commit(request_,q),true);
  assert.equal(a.io.commit(request_,q),false,'stale payment replay');
  return q.cost;
}
function recover(actors,kind){
  for(const a of actors)rests.begin(a.id,kind);
  now+=kind==='long'?8*3600:3600;
  return actors.map(a=>{
    const result=rests.apply(rests.finish(a.id).recovery);
    assert.equal(result.status,'applied');assert.equal(result.event.actorId,a.id);
    return result.event;
  });
}
for(const [i,a] of party.actors.entries()){
  const sel=packet.selections[members[i].pick];
  assert.ok(a.actor instanceof Actor);
  assert.equal(a.actor.w,refs[0].w);
  assert.equal(a.identity,sel.identity);
  assert.deepEqual(a.io.snapshot().state.slots,sel.profile.slots);
  assert.deepEqual(a.io.snapshot().state.prepared,[...a.access().prepared].sort());
  assert.equal(a.io.snapshot().state.temp,0);
  assert.equal(a.actor.con,'');
  if(!sel.subclass)continue;
  assert.equal(a.familyWeight,sel.familyWeight);
  assert.equal(a.subclass.acquiredAt,3);
  assert.deepEqual(a.subclass,sel.subclass);
  assert.equal(a.baseClass,sel.profile.cls);
  assert.equal(a.actor.p.short,sel.profile.short,'keep the source-selected subclass identity');
  assert.equal(a.subclass.active,a.access().level>=3);
  const feats=a.sourceInventory.filter(g=>g.acquisition?.kind==='subclass-feature');
  if(!a.subclass.active){assert.deepEqual(feats,[]);assert.deepEqual(rows(a,'subclass-always'),[]);}
  else assert.ok(feats.every(f=>f.acquisition.level<=a.access().level&&f.acquisition.parentRef));
}
for(const [lv,slots,limit,cantrips] of [[2,[],0,0],[3,[2,0,0,0],3,2],[5,[3,0,0,0],4,2],
  [11,[4,3,0,0],8,3],[20,[4,3,3,1],13,3]]){
  const a=find('Rogue',lv),s=a.access();
  assert.deepEqual(a.actor.slots,slots);
  assert.equal(a.occupancy.rulePreparationLimit,limit);
  assert.equal(a.occupancy.paidLearned,limit);
  assert.equal(s.fixedPrepared.length,limit);
  assert.deepEqual(s.ordinaryPrepared,[]);
  assert.deepEqual(s.longBook,[]);assert.deepEqual(s.shortBook,[]);
  assert.deepEqual(rows(a,'wizard-ritual'),[]);
  assert.equal(s.fullLongPreparation,false);
  assert.equal(a.subclass.casting.cantripChoiceLimit,cantrips);
  if(lv<3){assert.equal(a.subclass.casting.featureRef,null);assert.deepEqual(s.grants,[]);continue;}
  assert.equal(a.subclass.casting.ability,'int');assert.equal(a.actor.p.prime,a.actor.p.stat[3]);
  assert.equal(a.subclass.casting.progression,'1/3');
  assert.deepEqual(s.classCantrips,['Mage Hand']);
  assert.equal(a.subclass.casting.featureRef.name,'Spellcasting');
  assert.match(a.subclass.casting.featureRef.pointer,/^\/subclassFeature\//);
  assert.ok(rows(a,'paid-selection').every(g=>g.evidence.listOwner==='Wizard|XPHB' && g.ruleRef.sourceId===a.subclass.casting.featureRef.sourceId));
  assert.deepEqual(quotes(a,request(from(a,'paid-selection','Shield'),'slot')),[],'no fabricated reaction trigger');
  const before=a.actor.slots.slice(),cantrip=pay(a,from(a,'class-cantrip','Mage Hand'),'cantrip');
  assert.equal(cantrip.ruleRef.sourceId,a.subclass.casting.featureRef.sourceId);
  assert.deepEqual(a.actor.slots,before);
  pay(a,from(a,'paid-selection','Disguise Self'),'slot',1);
  assert.equal(a.actor.slots[0],before[0]-1);
}
for(const [lv,count] of [[2,0],[3,4],[5,6],[11,10],[20,10]]){
  const life=find('Cleric',lv),fiend=find('Warlock',lv);
  assert.equal(rows(life,'subclass-always').length,count);
  assert.equal(rows(fiend,'subclass-always').length,count);
  assert.equal(life.subclass.casting.featureRef.name,'Spellcasting');
  assert.equal(fiend.subclass.casting.featureRef.name,'Pact Magic');
  assert.equal(life.occupancy.confirmedVacancies,0);
  assert.ok(life.access().alwaysPrepared.every(n=>!life.access().ordinaryPrepared.includes(n)));
  assert.equal(fiend.occupancy.paidLearned,fiend.occupancy.rulePreparationLimit);
  assert.equal(fiend.access().ordinaryPrepared.length,0);
  assert.equal(fiend.access().fixedPrepared.length,fiend.occupancy.rulePreparationLimit);
  assert.equal(fiend.access().arcanum.length,lv===20?4:lv===11?1:0);
}
const w=find('Wizard',5),c=find('Cleric',5),k=find('Warlock',11),t=find('Rogue',5);
const kbefore=k.actor.slots.slice(),cbefore=c.actor.slots.slice(),tbefore=t.actor.p.slots.slice();
assert.notEqual(from(w,'spellbook','Mage Armor').ruleRef.sourceId,w.subclass.subjectRef.sourceId);
assert.equal(from(w,'spellbook','Mage Armor').ruleRef.name,'Spellcasting');
assert.notEqual(w.access().longBook.length,rows(w,'elective').length);
const notInBook=rows(w,'elective').find(g=>g.families.length===0&&!w.access().longBook.includes(g.resource)&&g.resource==='Levitate');
assert.ok(notInBook);assert.deepEqual(quotes(w,request(notInBook,'slot')),[]);
const ordinary=from(c,'class-list','Healing Word'),domain=from(c,'subclass-always','Aid'),patron=from(k,'subclass-always','Command');
assert.equal(domain.ruleRef.name,'Life Domain Spells');assert.equal(domain.evidence.unlockedAt,3);
assert.equal(patron.ruleRef.name,'Fiend Spells');assert.equal(patron.evidence.castingRef.name,'Pact Magic');
assert.deepEqual(quotes(c,request(from(c,'class-list','Aid'),'slot')),[],'domain access is not a paid ordinary occupation');
assert.deepEqual(quotes(find('Cleric',2),request(domain,'slot')),[]);
assert.deepEqual(quotes(k,request(domain,'slot')),[],'foreign actor grant');
assert.deepEqual(quotes(t,request(from(w,'wizard-ritual','Find Familiar'),'ritual')),[],'foreign book grant');
assert.deepEqual(quotes(k,request(patron,'arcanum')),[]);
assert.deepEqual(quotes(k,request(patron,'ritual')),[]);
assert.deepEqual(quotes(c,{claim:{spell:'Healing Word',grantId:domain.grantId,route:'slot'}}),[]);
assert.deepEqual(quotes(t,request(from(t,'paid-selection','Disguise Self'),'ritual')),[]);
const found=from(w,'wizard-ritual','Find Familiar');
const rs=request(found,'ritual'),oldRitualQuote=quotes(w,rs)[0];assert.ok(oldRitualQuote);
const actualShort=w.actor.p.short,identityQuote=quotes(w,rs)[0],identitySlots=w.actor.slots.slice();
w.actor.p.short='Unverified subclass';
assert.deepEqual(quotes(w,rs),[]);assert.equal(w.io.commit(rs,identityQuote),false);
assert.deepEqual(w.actor.slots,identitySlots);
w.actor.p.short=actualShort;assert.ok(quotes(w,rs).length);

book=false;revision++;
assert.deepEqual(quotes(w,rs),[]);assert.equal(w.io.commit(rs,oldRitualQuote),false);
book=true;components=false;revision++;assert.deepEqual(quotes(w,rs),[]);
components=true;revision++;
const slots=w.actor.slots.slice(),spends=consumed;
assert.equal(pay(w,found,'ritual').cast.timing.extraSeconds,600);
assert.deepEqual(w.actor.slots,slots);assert.equal(consumed,spends+1);
assert.equal(pay(c,domain,'slot',2).slotRank,2);
assert.equal(c.actor.slots[1],cbefore[1]-1);
assert.deepEqual(quotes(c,request(ordinary,'slot')),[],'same-turn slot already spent');
assert.equal(pay(k,patron,'slot').slotRank,5);
assert.deepEqual(k.actor.slots,kbefore.map((x,i)=>x-Number(i===4)));
const arc=from(k,'fixed-arcanum','True Seeing');
assert.equal(arc.ruleRef.name,'Mystic Arcanum');
assert.deepEqual(quotes(k,request(arc,'slot')),[]);
assert.equal(pay(k,arc,'arcanum').slotRank,null);
assert.deepEqual(quotes(k,request(arc,'arcanum')),[]);
const w20=find('Wizard',20),c20=find('Cleric',20),k20=find('Warlock',20);
assert.equal(pay(w20,from(w20,'spellbook','Wish'),'slot',9).slotRank,9);
assert.ok(quotes(c20,request(from(c20,'grand','Disguise Self'),'grand')).length);
assert.equal(pay(k20,from(k20,'fixed-arcanum','Glibness'),'arcanum').rank,8);
const [shortW]=recover([w,c,k,t],'short');
assert.deepEqual(k.actor.slots,kbefore);
assert.equal(c.actor.slots[1],cbefore[1]-1);
assert.equal(t.actor.slots[0],tbefore[0]-1);
assert.deepEqual(quotes(k,request(arc,'arcanum')),[],'short rest does not recover arcanum');
const oldW=w.access().ordinaryPrepared,addW=w.access().shortBook.find(n=>!oldW.includes(n));
assert.ok(addW);
assert.throws(()=>w.prepare(shortW,[...oldW.slice(1),notInBook.resource]),/invalid represented/);
book=false;assert.throws(()=>w.prepare(shortW,[...oldW.slice(1),addW]),/actual book/);
book=true;w.prepare(shortW,[...oldW.slice(1),addW]);
assert.ok(w.actor.prepared.has(addW));
const [longC,,longT]=recover([c,k,t],'long');
assert.deepEqual(c.actor.slots,cbefore);assert.deepEqual(t.actor.slots,tbefore);
assert.ok(quotes(k,request(arc,'arcanum')).length);
assert.throws(()=>t.prepare(longT,t.access().fixedPrepared),/no reviewed preparation window/);
assert.throws(()=>t.replaceCantrip(longT,'Mage Hand|XPHB','Mind Sliver|XPHB'),/replacement window/);
const oldC=c.access().ordinaryPrepared,addC=rows(c,'class-list').find(g=>!c.access().prepared.includes(g.resource)).resource;
assert.throws(()=>c.prepare(longC,[...oldC,addC]),/invalid represented/);
assert.throws(()=>c.prepare(longC,[...oldC.slice(1),'Aid']),/invalid represented/);
c.prepare(longC,[...oldC.slice(1),addC]);
assert.ok(c.actor.prepared.has(addC)&&c.actor.prepared.has('Aid'));
assert.equal(pay(c,ordinary,'slot').route,'slot');
for(const [i,a] of party.actors.entries()){assert.equal(a.actor,refs[i]);assert.equal(a.actor.p.short,packet.selections[members[i].pick].profile.short);}
const gaps=[...party.gaps].map(JSON.parse);
for(const name of ['Overchannel','Supreme Healing','Hurl Through Hell','Spell Thief','Mage Hand Legerdemain','Preserve Life','Evocation Savant'])
  assert.ok(gaps.some(g=>g.resource===name&&g.sourceRef?.pointer.startsWith('/subclassFeature/')),name);
assert.ok(gaps.some(g=>g.actorId===find('Rogue',11).id&&g.reason.includes('3 chosen cantrips')));
