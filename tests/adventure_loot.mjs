import assert from 'node:assert/strict';
import test from 'node:test';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';

const edition=resolve(process.argv[2]);
const load=name=>import(pathToFileURL(resolve(edition,'adventure',name+'.mjs')));
const {openLootScene,defaultSeats,budgetRules,availabilityDiagnostic}=await load('adventure_loot');
const {Actor}=await load('native');
const W='Wizard',A='Artificer',R='Rogue',WAND='Wand of Magic Missiles|XDMG';
const open=(opts={})=>openLootScene({fallbackWitness:()=>true,...opts});
const parcel=(id,items,notBefore=0)=>({id,items,notBefore});
const row=(h,id)=>h.referee().stock.find(x=>x.id===id);
const actor=(h,id)=>h.people.get(id).actor;
const done=r=>assert.equal(r?.type,'completion',r?.reason??r?.type);
const attempt=(h,id,itemId,fields)=>h.run(id,{adapterId:'loot:activate',itemId,...fields});
const shoots=n=>({charges:n,targets:Array(n+2).fill(R)});
const walk=(h,id,to)=>done(h.run(id,{adapterId:'loot:walk',to}));
const search=(h,id)=>done(h.run(id,{adapterId:'loot:search'}));
const copyScroll=(h,id,scrollId)=>h.run(id,{adapterId:'wizard:copy-scroll:'+id,scrollId,goldId:'study-gp'},{turn:false});

function castMissile(h){
  const w=h.people.get(W),g=w.sourceInventory.find(g=>g.resource==='Magic Missile'&&g.basis==='spellbook');
  assert(g);return h.run(W,{adapterId:'loot:cast',grantId:g.grantId,spell:'Magic Missile',route:'slot',rank:1,target:R});
}
function genuineLongRest(h,id){
  h.close(id);h.party.rests.begin(id,'long');const at=h.clock();
  h.session.advanceTo(at+21600);h.party.rests.activity(id,'light');
  if(id===A)done(h.item(A,'hold','tools:'+A));
  h.session.advanceTo(at+28800);
  const r=h.party.rests.apply(h.party.rests.finish(id).recovery);assert.equal(r.status,'applied');return r.event;
}

test('source tier caps and exact module/character/party identities',()=>{
  const {earned,initial}=budgetRules();
  assert.deepEqual(earned.map(x=>Object.values(x.counts)),[[6,4,1,0,0],[10,17,6,1,0],[3,7,11,7,2],[0,0,5,11,9]]);
  assert.deepEqual(initial.map(x=>x.counts),[{common:1},{common:1,uncommon:1},{common:2,uncommon:3,rare:1},{common:2,uncommon:4,rare:3,'very rare':1}]);
  assert.throws(()=>open({card:'1E'}),/scenario/);
  assert.throws(()=>open({mode:'forge',parcels:[parcel('p',['wand'])]}),/override/);
  assert.throws(()=>open({mode:'forge',initial:[{actorId:W,item:'healing'}]}),/starting allocation/);
  assert.throws(()=>open({initial:[{actorId:W,item:'healing'},{actorId:W,item:'healing'}]}),/allowance/);
  assert.throws(()=>open({initial:[{actorId:'player:Wizard',item:'healing'}]}),/PC seat/);
  assert.throws(()=>open({initial:[{actorId:W,item:'legacy-wand'}]}),/printing/);
  const t=open({mode:'tofw',initial:[{actorId:W,item:'legacy-wand'},{actorId:R,item:'legacy-web-scroll'}]});
  const [{characterId:w},{characterId:r}]=defaultSeats('tofw');
  const [x,y]=t.referee().stock;assert.equal(x.acquired.origin,'module-initial');
  assert.equal(x.acquired.subject,w);assert.equal(y.owner,r);assert.equal(x.acquired.chooser,'player:Wizard3');
  assert.equal(x.charges,7);assert.equal(y.spellUid,'Web|PHB');assert.deepEqual(t.referee().counts.earned,{});
  assert.throws(()=>open({mode:'tofw',initial:[{actorId:W,item:'healing'}]}),/allowance/);
  assert.throws(()=>open({mode:'tofw',initial:[{actorId:W,item:'legacy-wand'},{actorId:W,item:'legacy-web-scroll'}]}),/allowance/);
});

test('1C party reward is not stock until next-day receipt and cannot be double delivered',()=>{
  let received=false;
  const h=open({mode:'vault',legacyWandCharges:0,vaultWitness:({holder})=>holder===W&&received});
  const before=h.player(W).observe();assert.throws(()=>h.confirmVaultHandoff(W,'legacy-wand'),/handoff/);
  received=true;assert.throws(()=>h.confirmVaultHandoff(W,'legacy-healing'),/award choice/);
  const {deliveryAt}=h.confirmVaultHandoff(W,'legacy-wand');
  assert.throws(()=>h.confirmVaultHandoff(W,'legacy-wand'),/handoff/);assert.deepEqual(h.player(W).observe(),before);
  h.session.advanceTo(deliveryAt-1);assert.deepEqual(h.referee().stock,[]);
  h.session.advanceTo(deliveryAt);
  const [x]=h.referee().stock;assert.equal(x.acquired.at,deliveryAt);assert.equal(x.holder,W);
  assert.equal(x.owner,h.referee().partyId);assert.equal(x.acquired.chooser,null);assert.equal(x.charges,7);
  h.session.advanceTo(deliveryAt+86400);assert.equal(h.referee().stock.length,1);
  const late=open({mode:'vault',vaultWitness:()=>true});late.session.advanceTo(86400);
  assert.throws(()=>late.confirmVaultHandoff(W,'legacy-wand'),/timely/);
});

test('1E local search vs unseen stock, first take, loss and no reissue',()=>{
  const wet=open({mode:'forge',foundryWitness:()=>true,legacyWandCharges:5});
  const dry=open({mode:'forge',foundryWitness:()=>false});
  assert.deepEqual(wet.player(W).propose(),dry.player(W).propose());
  for(const h of [wet,dry]){assert(actor(h,W) instanceof Actor);walk(h,W,'shrine');}
  assert.deepEqual(wet.player(W).propose(),dry.player(W).propose());
  search(wet,W);search(dry,W);
  const [web,spider]=wet.stockFor('forge:shrine');assert.equal(wet.referee().stock.length,2);
  assert.equal(row(wet,web).spellUid,'Web|PHB');assert.equal(row(wet,spider).spellUid,'Spider Climb|PHB');
  assert.equal(row(wet,web).acquired,null);assert.equal(row(wet,web).owner,null);
  assert.deepEqual(dry.player(W).items(),[]);assert.deepEqual(wet.player(R).items(),[]);
  const before=wet.referee();assert.throws(()=>wet.item(R,'take',web),/physical item operation/);
  assert.deepEqual(wet.referee().stock,before.stock);
  done(wet.item(W,'take',web));assert.equal(row(wet,web).holder,W);
  const first=row(wet,web).acquired;assert.equal(first.subject,wet.referee().partyId);
  done(wet.item(W,'drop',web));done(wet.item(W,'take',web));assert.deepEqual(row(wet,web).acquired,first);
  assert.throws(()=>copyScroll(wet,W,web),/no current ordinary Wizard scroll/);
  wet.lose(web,'left in destroyed container');assert.equal(row(wet,web).alive,false);
  assert.throws(()=>wet.lose(web,'duplicate loss'),/no live/);
  search(wet,W);assert.deepEqual(wet.stockFor('forge:shrine'),[web,spider]);assert.equal(wet.referee().stock.length,2);
  walk(wet,W,'camp');walk(wet,W,'den');search(wet,W);search(wet,W);
  assert.equal(wet.stockFor('forge:den').length,4);assert.equal(wet.referee().stock.length,6);
});

test('legacy wand cap, actual dawn and distinct earned legacy potions',()=>{
  const h=open({mode:'forge',foundryWitness:()=>true,escortWitness:()=>true,legacyWandCharges:6});
  assert.throws(()=>h.receiveEscortReward(W),/return/);
  walk(h,W,'hoard');search(h,W);const [wand,potion]=h.stockFor('forge:hoard');
  done(h.item(W,'take',wand));walk(h,W,'camp');
  const hp=actor(h,R).hp,slots=[...actor(h,W).slots];
  done(attempt(h,W,wand,shoots(4)));assert.equal(row(h,wand).charges,2);assert(actor(h,R).hp<hp);
  assert.deepEqual(actor(h,W).slots,slots);assert.equal(row(h,potion).holder,null);
  h.session.advanceTo(21600);
  const recharge=h.referee().history.find(e=>e.itemId===wand&&e.kind==='dawn-recharge');
  assert.equal(recharge.after,Math.min(7,2+recharge.die+1));assert.equal(row(h,wand).charges,recharge.after);
  h.session.advanceTo(86400);const [first,second]=h.receiveEscortReward(W);
  assert.notEqual(first,second);assert.equal(row(h,first).acquired.subject,h.referee().partyId);
  assert.throws(()=>h.receiveEscortReward(R),/return/);done(h.item(W,'hold',first));
  const event=attempt(h,W,first,{target:R});done(event);assert.equal(event.channel,'main');
  assert.equal(row(h,first).endReason,'consumed');assert(row(h,second).alive);
  const after=actor(h,R).hp;assert.throws(()=>attempt(h,W,first,{target:R}),/legal current/);assert.equal(actor(h,R).hp,after);
});

test('hidden charge history does not leak into proposals or price before use',()=>{
  const make=charges=>{
    const h=open({mode:'forge',foundryWitness:()=>true,legacyWandCharges:charges});walk(h,W,'hoard');search(h,W);
    const [id]=h.stockFor('forge:hoard');done(h.item(W,'take',id));walk(h,W,'camp');return [h,id];
  };
  const [left,id]=make(0),[right,id2]=make(7);assert.equal(id,id2);
  for(const h of [left,right])h.ownTurn(W);
  assert.deepEqual(left.player(W).propose(),right.player(W).propose());
  const d={adapterId:'loot:activate',itemId:id,...shoots(1)};
  assert.deepEqual(left.session.quotes(W,d).map(q=>[q.cost,q.duration,q.channel]),right.session.quotes(W,d).map(q=>[q.cost,q.duration,q.channel]));
  assert.equal(left.run(W,d).type,'failure');done(right.run(W,d));
  assert.equal(row(left,id).charges,0);assert.equal(row(right,id).charges,6);
  assert.equal(left.referee().history.filter(e=>e.kind==='magic-missile').length,0);
});

test('fallback milestone, shared caps, atomic rejection and no transfer or loss refund',()=>{
  let milestone=false;
  const h=open({initial:[{actorId:W,item:'healing'},{actorId:R,item:'wand'}],fallbackWitness:()=>milestone,
    parcels:[parcel('good',Array(10).fill('healing'),60),parcel('bad',['wand','healing'],60),parcel('other',Array(17).fill('wand'),60),parcel('over',['pearl'],60)]});
  assert.equal(h.referee().stock.length,2);assert.throws(()=>h.claimFallback('good',W),/unearned/);
  h.session.advanceTo(60);assert.throws(()=>h.claimFallback('good',W),/unearned/);milestone=true;
  const ids=h.claimFallback('good',W);assert.equal(new Set(ids).size,10);
  const before=h.referee();assert.throws(()=>h.claimFallback('bad',R),/tier/);assert.deepEqual(h.referee(),before);
  done(h.item(W,'give',ids[0],R));assert.equal(row(h,ids[0]).holder,R);assert.equal(row(h,ids[0]).owner,h.referee().partyId);
  done(h.item(R,'drop',ids[0]));done(h.item(W,'take',ids[0]));h.lose(ids[0],'lost');
  assert.throws(()=>h.claimFallback('good',R),/unearned/);assert.throws(()=>h.claimFallback('bad',R),/tier/);
  h.claimFallback('other',R);assert.throws(()=>h.claimFallback('over',W),/tier/);
  assert.deepEqual(h.referee().counts.earned,{common:10,uncommon:17});
  const t1=open({seats:defaultSeats('vault'),parcels:[parcel('five',Array(5).fill('wand'))]});
  assert.throws(()=>t1.claimFallback('five',W),/tier/);assert.equal(t1.referee().stock.length,0);
});

test('bonus healing, legal attunement and a real slot recovered only once per dawn',()=>{
  const h=open({parcels:[parcel('supply',['wand','healing','pearl','pearl'])]});
  const [wand,potion,pearl,duplicate]=h.claimFallback('supply',W),w=actor(h,W),r=actor(h,R);
  done(h.item(W,'hold',wand));assert.throws(()=>attempt(h,W,wand,shoots(4)),/legal current/);
  const hp=r.hp,n=w.slots[0];done(attempt(h,W,wand,shoots(1)));assert(r.hp<hp);assert.equal(w.slots[0],n);
  assert.equal(row(h,wand).charges,6);assert.equal(h.player(W).items().find(i=>i.id===wand).charges,null);
  done(h.item(W,'hold',potion));const wounded=r.hp;
  const event=attempt(h,W,potion,{target:R});done(event);assert.equal(event.channel,'bonus');assert(r.hp>wounded);
  assert.throws(()=>attempt(h,W,potion,{target:R}),/legal current/);done(h.item(W,'stow',wand));
  done(h.item(W,'give',pearl,R));h.close(R);assert.throws(()=>h.beginAttuning(R,pearl),/legal attunement/);
  done(h.item(R,'give',pearl,W));done(castMissile(h));assert.equal(w.slots[0],n-1);
  assert.throws(()=>attempt(h,W,pearl,{rank:1}),/legal current/);h.close(W);
  h.beginAttuning(W,pearl);assert.throws(()=>h.finishAttuning(W),/short rest/);
  h.session.advanceTo(h.clock()+3600);assert.equal(h.finishAttuning(W),true);
  assert.equal(w.slots[0],n-1);
  assert.equal(w.used.has('recovery'),false);
  assert.equal(h.referee().history.filter(e=>e.kind==='declined-arcane-recovery').length,1);
  done(h.item(W,'stow',pearl));done(h.item(W,'hold',duplicate));h.close(W);
  assert.throws(()=>h.beginAttuning(W,duplicate),/legal attunement/);
  done(attempt(h,W,pearl,{rank:1}));assert.equal(w.slots[0],n);assert.equal(row(h,pearl).charges,0);
  done(castMissile(h));assert.equal(attempt(h,W,pearl,{rank:1}).type,'failure');assert.equal(w.slots[0],n-1);
  h.session.advanceTo(21600);done(attempt(h,W,pearl,{rank:1}));assert.equal(w.slots[0],n);
  assert.equal(h.referee().history.filter(e=>e.kind==='slot-restored').length,2);
});

test('dedicated focus does not consume the next normal Arcane Recovery',()=>{
  const h=open({parcels:[parcel('supply',['pearl'])]});
  const [pearl]=h.claimFallback('supply',W),w=actor(h,W),n=w.slots[0];
  done(castMissile(h));done(h.item(W,'hold',pearl));h.close(W);
  h.beginAttuning(W,pearl);h.session.advanceTo(h.clock()+3600);
  assert(h.finishAttuning(W));assert.equal(w.slots[0],n-1);
  assert.equal(w.used.has('recovery'),false);
  done(h.item(W,'stow',pearl));h.close(W);
  h.party.rests.begin(W,'short');h.session.advanceTo(h.clock()+3600);
  assert.equal(h.party.rests.apply(h.party.rests.finish(W).recovery).status,'applied');
  assert.equal(w.slots[0],n);assert(w.used.has('recovery'));
  assert.equal(row(h,pearl).charges,1);
  assert.throws(()=>attempt(h,W,pearl,{rank:1}),/legal current/);
});

test('injected native scroll pays time and GP on both Arcana outcomes; no preparation rewrite',()=>{
  const results=new Set();
  for(const seed of [1,2,3,9,28,42,123,2026,2027,2028,32001]){
    const h=open({seed,goldGp:100,parcels:[parcel('copy',['shatter-scroll','web-scroll'],30)]});
    const w=h.people.get(W),before=w.access().ordinaryPrepared.slice();
    assert(!h.player(W).book().contents.includes('Shatter'));
    assert(!h.player(W).propose().attempts.some(a=>a.adapterId.startsWith('wizard:copy')));
    h.session.advanceTo(30);const [scroll,known]=h.claimFallback('copy',R);
    assert.throws(()=>copyScroll(h,W,scroll),/no current ordinary Wizard scroll/);
    done(h.item(R,'give',scroll,W));done(h.item(R,'give',known,W));h.close(R);
    done(h.item(W,'stow',known));h.close(W);
    assert.throws(()=>copyScroll(h,W,known),/no current ordinary Wizard scroll/);
    const now=h.clock();done(copyScroll(h,W,scroll));assert.equal(h.clock()-now,14400);
    const b=h.player(W).book(),receipt=b.history.at(-1);results.add(receipt.status);
    assert.equal(receipt.roll.dc,12);assert.equal(receipt.scrollDestroyed,true);assert.equal(receipt.goldSpent,100);
    assert.equal(h.inventory.inspect('study-gp').quantity,0);assert.equal(row(h,scroll).alive,false);
    assert.equal(b.contents.includes('Shatter'),receipt.roll.total>=12);
    assert.deepEqual(w.access().ordinaryPrepared,before);assert.throws(()=>copyScroll(h,W,scroll),/no current ordinary Wizard scroll/);
    if(results.size===2)break;
  }
  assert.deepEqual([...results].sort(),['check-failed','copied']);
  const noGold=open({parcels:[parcel('copy',['shatter-scroll'])]});const [s]=noGold.claimFallback('copy',W);
  assert.throws(()=>copyScroll(noGold,W,s),/no current ordinary Wizard scroll/);assert(row(noGold,s).alive);
});

test('real EFA tools/long rest create separate stock; Charge spends actual slot, never on an external wand',()=>{
  const h=open({parcels:[parcel('external',['wand'])]});const [external]=h.claimFallback('external',A);
  const a=h.people.get(A);
  assert(a.rmi.view().knownPlans.includes(WAND));assert.throws(()=>a.rmi.create({},[WAND]),/completed RMI rest/);
  done(h.item(A,'stow','shield:'+A));const rest=genuineLongRest(h,A);
  const [id]=a.rmi.create(rest,[WAND]).created;
  assert.notEqual(external,id);assert.equal(h.referee().rmi.items.length,1);assert.deepEqual(h.referee().counts.earned,{uncommon:1});
  assert.throws(()=>a.rmi.create(rest,['Alchemy Jug|XDMG']),/completed RMI|not this actor/);
  assert.throws(()=>h.run(A,{adapterId:'loot:rmi-charge',itemId:external,rank:1}),/own RMI/);
  const n=a.actor.slots[0];done(h.item(A,'take',id));done(attempt(h,A,id,shoots(2)));
  assert.equal(a.actor.slots[0],n);assert.equal(h.inventory.inspect(id).rmi.charges,5);
  done(h.run(A,{adapterId:'loot:rmi-charge',itemId:id,rank:1}));
  assert.equal(a.actor.slots[0],n-1);assert.equal(h.inventory.inspect(id).rmi.charges,6);
  assert.equal(row(h,external).charges,7);assert.deepEqual(h.referee().counts.earned,{uncommon:1});
});

test('runnable lower/upper diagnostic reports matched checkpoints, not total prior stock',()=>{
  const d=availabilityDiagnostic();
  for(const k of ['module','fallback']){
    assert.equal(d.lower[k].at,d.upper[k].at);assert.deepEqual(d.lower[k].physical,[]);assert.equal(d.upper[k].prior,'not reconstructed');
  }
  assert.equal(d.upper.module.physical.length,8);assert.equal(d.upper.fallback.physical.length,4);
  assert(d.upper.module.physical.every(x=>x.holder===null&&x.acquiredAt===null));
  assert.equal(d.upper.module.physical.filter(x=>x.spellUid?.endsWith('|PHB')).length,6);
  assert.deepEqual(d.upper.module.counts.earned,{});assert.deepEqual(d.upper.fallback.counts.earned,{uncommon:3});
});
