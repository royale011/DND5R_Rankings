// Real Cold source Actor/IO, shared physical inventory and Session clock.
// The books, scrolls, GP, study bench and cooperative recipient are explicitly
// initial fixtures. No module acquisition, purchase or spell target effect is
// represented by these transactions.
import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {writeFileSync} from 'node:fs';
const [dir,evidencePath]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const [{openParty},{Actor,Dice},{createCastingInventory,bindCastingActor},{createInformationState,createInformationResolver},{AdventureSession}]=await Promise.all(
  ['party_source','native','casting_inventory','information','session_core'].map(load));
const traces=[];
function fixture({level=5,seed=2,gold=500,spell='Shatter',rank=2,scrollHolder='w',bookHolder='w',pouch=true,bindInventory=true,retryScroll=false,handLoad=false}={}){
  let session;
  const clock=()=>session?.now??0;
  const zone=id=>session?session.position(id).at:'study';
  const items=[{id:'book',kind:'spellbook',owner:'w',holder:bookHolder,held:false,sourceRef:'fixture:own-source-book'},
    {id:'gold',kind:'gold',valueCp:100,quantity:gold,holder:'w',sourceRef:'fixture:existing-gp'},
    {id:'scroll',kind:'spell-scroll',uid:`Spell Scroll (Level ${rank})|XDMG`,scrollLevel:rank,spellUid:spell+'|XPHB',
      holder:scrollHolder,sourceRef:'fixture:existing-scroll'}];
  if(pouch)items.push({id:'pouch',kind:'component-pouch',holder:'w',sourceRef:'fixture:existing-pouch'});
  if(handLoad)items.push({id:'hand-load',kind:'plain',holder:'w',held:true,sourceRef:'fixture:ordinary-hand-load'});
  if(retryScroll)items.push({id:'retry-scroll',kind:'spell-scroll',uid:`Spell Scroll (Level ${rank})|XDMG`,scrollLevel:rank,
    spellUid:spell+'|XPHB',holder:'w',sourceRef:'fixture:separate-existing-retry-scroll'});
  const inventory=createCastingInventory({actors:['w','friend'].map(id=>({id,hands:2,canSpeak:true,sourceRef:'fixture:physical-person'})),
    items,clock,locate:zone,withinReach:({actorId,at})=>zone(actorId)===at,accepts:()=>true});
  const dice=new Dice(seed),party=openParty({clock,dice,members:[
    {id:'w',pick:`Wizard:${level}:0:0:0:0`,inventory:inventory.forActor('w'),lastLongRestFinished:null,
      scribing:{bookId:'book',workZone:'study',sourceRef:'fixture:dedicated-study-bench'}},
    {id:'friend',pick:'Wizard:1:0:0:0:0',inventory:inventory.forActor('friend'),lastLongRestFinished:null}],
    createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:clock}})});
  const [w,friend]=party.actors,members=new Map(party.actors.map(x=>[x.id,x]));
  const meta={edition:party.edition,sourceRef:'fixture:uninterrupted-payment-only',testRefs:['tests/adventure_wizard_scribing.mjs']};
  const cast={...meta,id:'cast',propose:()=>[],precheck(o,d){
    const m=members.get(o.actorId),claim={spell:d.spell,grantId:d.grantId,route:d.route,rank:d.rank};
    const q=m.io.enumerate({claim},m.io.snapshot())[0];assert(q);
    assert(!m.actor.con,'this uninterrupted casting fixture has no prior concentration');
    return {channel:q.cost.channel,duration:q.cost.duration,payment:{timing:'start',claim}};
  },begin:()=>({ok:true}),resolve:()=>({ok:true})};
  const world={...meta,id:'world',propose:()=>[],precheck(){throw Error('not a declaration');},begin:()=>({ok:true}),resolve:()=>({ok:true}),
    world(ctx){return {ok:true,effects:ctx.attempt.effects??[],interruptActors:ctx.attempt.interruptActors??[],reason:'fixture interruption'};}};
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'study'})),
    zones:['study','away'].map(id=>({id,sourceRef:'fixture:zone'})),
    edges:[{id:'out',from:'study',to:'away',sourceRef:'fixture:edge'},{id:'back',from:'away',to:'study',sourceRef:'fixture:edge'}],
    knowledgeView:()=>[],geometry:{sense:()=>[]},adapters:[...w.scribing.adapters(),cast,world,
      ...inventory.adapters({...meta,timing:()=>({channel:'main',duration:6})})]});
  if(bindInventory)inventory.bindSession(session);
  const copy=(scrollId='scroll')=>session.quotes('w',{adapterId:'wizard:copy-scroll:w',scrollId,goldId:'gold'})[0];
  const perform=q=>{const id=session.start(q);session.advanceTo(clock()+q.duration);return id;};
  const item=(actorId,kind,itemId,to)=>perform(session.quotes(actorId,{adapterId:'inventory:'+kind,itemId,...(to?{to}:{})})[0]);
  function claim(name,basis='spellbook',route='slot',rank=null){
    const g=w.sourceInventory.find(g=>g.resource===name&&g.basis===basis);assert(g?.grantId,name);
    return {spell:name,grantId:g.grantId,route,...(rank!==null?{rank}:{})};
  }
  const quotes=c=>w.io.enumerate({claim:c},w.io.snapshot());
  const castNow=c=>perform(session.quotes('w',{adapterId:'cast',...c})[0]);
  function rest(kind){
    party.rests.begin('w',kind);session.advanceTo(clock()+(kind==='short'?3600:28800));
    return party.rests.apply(party.rests.finish('w').recovery).event;
  }
  const capture=label=>traces.push({label,fixture:{level,seed,gold,spell,rank,retryScroll},now:clock(),book:w.scribing.view(),physical:inventory.history(),
    inventory:['scroll',...(retryScroll?['retry-scroll']:[]),'book','gold'].map(x=>inventory.inspect(x)),actor:w.io.snapshot(),session:session.audit(),assessment:session.assessment()});
  return {session,clock,party,w,friend,inventory,dice,copy,perform,item,claim,quotes,castNow,rest,capture};
}

test('two-hour-per-rank work pays real GP, destroys source and adds no ordinary preparation or recovery',()=>{
  const h=fixture(),{w,inventory,session}=h,identity=w.actor;
  assert(w.actor instanceof Actor);w.actor.hp-=3;
  h.castNow(h.claim('Magic Missile','spellbook','slot',1));
  const before=w.io.snapshot(),prepared=[...w.access().prepared],book=[...w.access().longBook];
  const q=h.copy();assert.equal(q.duration,14400);
  const pure=JSON.stringify({state:w.io.snapshot(),items:inventory.history(),dice:h.dice.x,clock:h.clock(),book:w.scribing.view()});
  for(let i=0;i<10;i++){h.copy();session.view('w');}
  assert.equal(JSON.stringify({state:w.io.snapshot(),items:inventory.history(),dice:h.dice.x,clock:h.clock(),book:w.scribing.view()}),pure);
  h.perform(q);
  assert.equal(h.clock(),14406);assert.equal(w.actor,identity);
  assert.equal(w.actor.hp,before.state.hp);assert.deepEqual(w.actor.slots,before.state.slots);
  assert.equal(w.actor.slotTurn,before.state.slotTurn);
  assert.deepEqual(w.access().prepared,prepared);assert(w.access().longBook.includes('Shatter'));
  assert.equal(w.access().longBook.length,book.length+1);
  assert.equal(inventory.inspect('gold').quantity,400);assert.equal(inventory.inspect('scroll').alive,false);
  assert.deepEqual(h.quotes(h.claim('Shatter','spellbook','slot',2)),[]);
  assert.throws(()=>session.start(q),/stale/);assert.throws(()=>h.copy(),/no current/);
  assert.equal(w.scribing.view().history.at(-1).status,'copied');
  assert.equal(session.assessment().scorable,true);h.capture('rank2-success-continuity');
});

test('natural failed INT Arcana spends full dedicated time and GP and destroys scroll without learning',()=>{
  const h=fixture({seed:1,spell:'Glyph of Warding',rank:3}),before=h.w.io.snapshot();
  h.perform(h.copy());const end=h.w.scribing.view().history.at(-1);
  assert.equal(end.status,'check-failed');assert(end.roll.total<end.roll.dc);
  assert.equal(h.clock(),21600);assert.equal(h.inventory.inspect('gold').quantity,350);
  assert.equal(h.inventory.inspect('scroll').alive,false);assert(!h.w.access().longBook.includes('Glyph of Warding'));
  assert.deepEqual(h.w.actor.slots,before.state.slots);assert.equal(h.session.assessment().scorable,true);h.capture('rank3-natural-failure');
});

test('native Exhaustion present before completion changes original seed28 success into a paid failure',()=>{
  const h=fixture({seed:28}),actor=h.w.actor;assert(Object.hasOwn(actor,'exhaust'));assert.equal(actor.exhaust,0);
  const q=h.copy();h.session.start(q);h.session.advanceTo(120);
  // Existing native state boundary only: this fixture does not claim to have
  // executed an Exhaustion-granting hazard or spell.
  actor.exhaust=1;h.session.advanceTo(q.duration);
  const last=h.w.scribing.view().history.at(-1);
  assert.deepEqual(last.roll.faces,[5]);assert.equal(last.roll.baseTotal,12);assert.equal(last.roll.exhaustion,1);
  assert.equal(last.roll.exhaustionPenalty,2);assert.equal(last.roll.total,10);assert.equal(last.roll.dc,12);
  assert.equal(last.roll.exhaustionSource.name,'Exhaustion');assert.equal(last.status,'check-failed');
  assert.equal(h.inventory.inspect('gold').quantity,400);assert.equal(h.inventory.inspect('scroll').alive,false);
  assert(!h.w.access().longBook.includes('Shatter'));assert.equal(h.w.actor,actor);assert.equal(h.clock(),14400);
  assert.equal(h.session.assessment().scorable,true);h.capture('seed28-live-exhaustion-failure');
});

test('zero Exhaustion and a changed completion state use the actual completion-time penalty',()=>{
  for(const atStart of [0,1]){
    const h=fixture({seed:28});h.w.actor.exhaust=atStart;
    const q=h.copy();h.session.start(q);h.session.advanceTo(120);h.w.actor.exhaust=0;
    h.session.advanceTo(q.duration);const last=h.w.scribing.view().history.at(-1);
    assert.equal(last.roll.exhaustionPenalty,0);assert.equal(last.roll.total,12);assert.equal(last.status,'copied');
    assert.equal(h.inventory.inspect('gold').quantity,400);h.capture('seed28-completion-exhaustion-'+atStart+'-to-0');
  }
});

test('actual Long Rest removes native Exhaustion before a later attempt on a second real scroll',()=>{
  const h=fixture({seed:28,retryScroll:true}),actor=h.w.actor;actor.exhaust=1;h.perform(h.copy());
  assert.equal(h.w.scribing.view().history.at(-1).status,'check-failed');assert.equal(actor.exhaust,1);
  h.rest('long');assert.equal(actor.exhaust,0);assert.equal(h.w.actor,actor);
  h.perform(h.copy('retry-scroll'));const last=h.w.scribing.view().history.at(-1);
  assert.equal(last.roll.exhaustion,0);assert.equal(last.roll.exhaustionPenalty,0);
  assert.equal(last.roll.total,last.roll.baseTotal);assert.equal(last.status,last.roll.total>=last.roll.dc?'copied':'check-failed');
  assert.equal(h.inventory.inspect('gold').quantity,300);assert.equal(h.inventory.inspect('scroll').alive,false);
  assert.equal(h.inventory.inspect('retry-scroll').alive,false);assert.equal(h.clock(),57600);
  h.capture('real-rest-removes-exhaustion-before-next-scroll');
});

test('invalid or unbound native Exhaustion cannot silently become an ordinary copying check',()=>{
  for(const level of [undefined,null,NaN,Infinity,-1,.5,6,'1']){
    const h=fixture();h.w.actor.exhaust=level;
    assert.equal(h.w.scribing.view().checkContext.bound,false);assert.throws(()=>h.copy(),/Unbound actual Exhaustion/);
    assert.equal(h.inventory.inspect('gold').quantity,500);assert.equal(h.inventory.inspect('scroll').alive,true);
  }
  const h=fixture(),q=h.copy();h.session.start(q);h.session.advanceTo(120);const dice=h.dice.x;
  h.w.actor.exhaust=undefined;h.session.advanceTo(q.duration);
  assert(h.w.scribing.view().executionGap.includes('Exhaustion'));assert.equal(h.dice.x,dice);
  assert.equal(h.inventory.inspect('gold').quantity,500);assert.equal(h.inventory.inspect('scroll').alive,true);
  assert(!h.w.access().longBook.includes('Shatter'));assert.equal(h.session.assessment().scorable,false);
  h.capture('invalid-exhaustion-during-work-remains-gap');
});

test('Wizard5 real short rest changes exactly one preparation, then original IO pays',()=>{
  const h=fixture();h.perform(h.copy());const actor=h.w.actor,access=h.w.access();
  assert.throws(()=>h.w.prepare({kind:'short-rest',completed:true,at:h.clock()},access.ordinaryPrepared),/not at/);
  const e=h.rest('short');
  h.w.prepare(e,h.w.access().ordinaryPrepared.map((n,i)=>i===0?'Shatter':n));
  assert(h.w.actor.prepared.has('Shatter'));const before=h.w.actor.slots.slice();
  h.castNow(h.claim('Shatter','spellbook','slot',2));
  assert.equal(h.w.actor.slots[1],before[1]-1);assert.equal(h.w.actor,actor);
  assert.throws(()=>h.w.prepare(e,access.ordinaryPrepared),/not at/);
  assert.equal(h.session.assessment().scorable,true);h.capture('real-short-rest-prepare-payment');
});

test('Wizard1 cannot use short rest preparation; real long rest can prepare copied spell',()=>{
  const h=fixture({level:1,spell:'Thunderwave',rank:1});h.perform(h.copy());
  const sr=h.rest('short'),old=h.w.access().ordinaryPrepared;
  assert.throws(()=>h.w.prepare(sr,old.map((n,i)=>i===0?'Thunderwave':n)),/no reviewed/);
  assert.deepEqual(h.quotes(h.claim('Thunderwave','spellbook','slot',1)),[]);
  const lr=h.rest('long');h.w.prepare(lr,old.map((n,i)=>i===0?'Thunderwave':n));
  const before=h.w.actor.slots.slice();h.castNow(h.claim('Thunderwave','spellbook','slot',1));
  assert.equal(h.w.actor.slots[0],before[0]-1);h.capture('real-long-rest-prepare-payment');
});

test('copied unprepared ritual uses Ritual Adept and actual book, no slot or free preparation',()=>{
  const h=fixture({level:1,spell:'Alarm',rank:1});h.perform(h.copy());
  assert(!h.w.access().prepared.includes('Alarm'));
  const ritual=h.claim('Alarm','wizard-ritual','ritual',1),before=h.w.actor.slots.slice(),q=h.quotes(ritual)[0];
  assert(q);assert.equal(q.cost.ruleRef.name,'Ritual Adept');assert.equal(q.cost.duration,660);
  h.castNow(ritual);assert.equal(h.clock(),7860);assert.deepEqual(h.w.actor.slots,before);
  assert(!h.w.actor.prepared.has('Alarm'));
  h.item('w','give','book','friend');assert.deepEqual(h.quotes(ritual),[]);
  h.item('friend','give','book','w');assert(h.quotes(ritual).length);
  h.capture('ritual-read-custody');
});

test('copy cost is not the source spell slot or expensive/consumed casting material',()=>{
  const h=fixture({spell:'Glyph of Warding',rank:3,pouch:false}),before=h.w.actor.slots.slice();
  h.perform(h.copy());assert.equal(h.w.scribing.view().history.at(-1).status,'copied');
  assert.deepEqual(h.w.actor.slots,before);assert.equal(h.inventory.inspect('gold').quantity,350);
  const e=h.rest('short');h.w.prepare(e,h.w.access().ordinaryPrepared.map((n,i)=>i===0?'Glyph of Warding':n));
  assert.deepEqual(h.quotes(h.claim('Glyph of Warding','spellbook','slot',3)),[],'casting still needs its consumed costly material');
  h.capture('copy-versus-casting-costs');
});

test('missing GP, wrong list, class rank, source or personal book never begin a free copy',()=>{
  for(const setup of [{gold:99},{spell:'Bless',rank:1},{level:1,spell:'Fireball',rank:3},{scrollHolder:'friend'},{bookHolder:'friend'}]){
    const h=fixture(setup),before=h.w.io.snapshot(),items=h.inventory.history();
    assert.throws(()=>h.copy(),/no current/);assert.deepEqual(h.w.io.snapshot(),before);assert.deepEqual(h.inventory.history(),items);
  }
});

test('custody mutation makes a quote stale, copied/forged ticket cannot reserve or spend',()=>{
  const h=fixture(),q=h.copy(),start=h.inventory.inspect('gold').quantity;
  assert.throws(()=>h.session.start({...q}),/unknown/);
  h.item('w','give','scroll','friend');assert.throws(()=>h.session.start(q),/stale/);
  assert.throws(()=>h.copy(),/no current/);assert.equal(h.inventory.inspect('gold').quantity,start);
  assert.equal(h.inventory.inspect('scroll').alive,true);
});

test('dedicated interval cannot also recover as a rest or reserve the same resources twice',()=>{
  const h=fixture(),q=h.copy(),q2=h.copy();h.session.start(q);
  assert.throws(()=>h.session.start(q2),/stale|occupied/);
  assert.throws(()=>h.party.rests.begin('w','short'),/overlap/);
  h.session.advanceTo(q.duration);assert.equal(h.inventory.inspect('gold').quantity,400);
  const r=fixture();r.party.rests.begin('w','short');assert.throws(()=>r.copy(),/no current/);
});

test('interruption retains elapsed time and unresolved reservation, never rolls or grants success',()=>{
  const h=fixture(),dice=h.dice.x;h.session.start(h.copy());h.session.advanceTo(300);
  h.session.interrupt('w','actual interruption','fixture:interruption');
  assert.equal(h.clock(),300);assert.equal(h.dice.x,dice);assert(h.w.scribing.view().executionGap);
  assert.equal(h.inventory.inspect('scroll').alive,true);assert.equal(h.inventory.inspect('gold').quantity,500);
  assert(!h.w.access().longBook.includes('Shatter'));assert.equal(h.session.assessment().scorable,false);
  assert.throws(()=>h.copy(),/no current/);h.session.advanceTo(20000);assert(!h.w.access().longBook.includes('Shatter'));
  h.capture('interruption-cost-progress-gap');
});

test('leaving and returning during work does not count as continuous time at the writing bench',()=>{
  const h=fixture();h.session.start(h.copy());
  for(const [at,edgeId,from,to] of [[60,'out','study','away'],[120,'back','away','study']])
    h.session.schedule({adapterId:'world',at,sourceRef:'fixture:actual-forced-transfer',effects:[{kind:'transfer',mode:'movement',edgeId,
      from,to,ids:['w'],capacity:5,loads:[{id:'w',units:1}]}]});
  h.session.advanceTo(14400);assert(!h.w.access().longBook.includes('Shatter'));
  assert.equal(h.inventory.inspect('scroll').alive,true);assert(h.w.scribing.view().executionGap);
  assert.equal(h.session.assessment().scorable,false);h.capture('movement-breaks-dedicated-work');
});

test('newly acquired book grants survive both orders of real cantrip and ordinary preparation changes',()=>{
  for(const cantripFirst of [true,false]){
    const h=fixture();h.perform(h.copy());const event=h.rest('long');
    const prepare=()=>h.w.prepare(event,h.w.access().ordinaryPrepared.map((n,i)=>i===0?'Shatter':n));
    const replace=()=>h.w.replaceCantrip(event,'Fire Bolt|XPHB','Message|XPHB');
    if(cantripFirst){replace();prepare();}else{prepare();replace();}
    assert(h.w.access().classCantrips.includes('Message'));assert(!h.w.access().classCantrips.includes('Fire Bolt'));
    assert(h.w.access().longBook.includes('Shatter'));assert(h.w.access().shortBook.includes('Shatter'));
    const spell=h.claim('Shatter','spellbook','slot',2),before=h.w.actor.slots[1];
    h.castNow(spell);assert.equal(h.w.actor.slots[1],before-1);
    assert.equal(h.session.assessment().scorable,true);h.capture('cantrip-and-book-'+cantripFirst);
  }
});

test('a prior native casting ticket is stale after book acquisition without changed preparation',()=>{
  const h=fixture(),claim=h.claim('Magic Missile','spellbook','slot',1),s=h.w.io.snapshot(),q=h.quotes(claim)[0];
  assert(q);h.perform(h.copy());
  assert.deepEqual(h.w.access().prepared,s.state.prepared);
  assert.equal(h.w.io.commit({claim},{...q,expectedVersion:s.version}),false);
  assert.equal(h.w.io.snapshot().state.slots[0],s.state.slots[0]);
});

test('Arcana proficiency is not a copying prerequisite (explicit same-Actor skill state boundary)',()=>{
  const h=fixture({level:1,seed:3,spell:'Thunderwave',rank:1});
  // This is a declared ability-state boundary, not a claim that the selected
  // background/growth acquired a different skill allocation.
  h.w.actor.p.trained.delete('Arcana');
  h.w.actor.p.mod.Arcana=h.w.actor.p.stat[3]; // native stat already stores ability modifiers
  assert(!h.w.actor.p.trained.has('Arcana'));h.perform(h.copy());
  const last=h.w.scribing.view().history.at(-1);
  assert.equal(last.status,'copied');assert.equal(last.roll.modifier,h.w.actor.p.mod.Arcana);
  h.capture('untrained-arcana-state-boundary');
});

test('lost class qualification during work cannot turn a paid reservation into learning',()=>{
  const h=fixture(),q=h.copy();h.session.start(q);h.session.advanceTo(60);
  h.w.actor.p.level=4; // explicit boundary probe; live level changes are not implemented
  h.session.advanceTo(q.duration);
  assert(!h.w.access().longBook.includes('Shatter'));assert(h.w.scribing.view().executionGap);
  assert.equal(h.inventory.inspect('scroll').alive,true);assert.equal(h.session.assessment().scorable,false);
});

test('unbound preparation mutation cannot cause a partially learned spell without the copy cost',()=>{
  const h=fixture(),q=h.copy();h.session.start(q);h.session.advanceTo(60);
  h.w.actor.prepared.add('Shatter'); // explicit inconsistent-authority boundary, not a legal prepare action
  h.session.advanceTo(q.duration);
  assert(!h.w.access().longBook.includes('Shatter'));assert(h.w.scribing.view().executionGap);
  assert.equal(h.inventory.inspect('scroll').alive,true);
  assert.equal(h.inventory.inspect('gold').quantity,500);assert.equal(h.session.assessment().scorable,false);
});

test('actual interrupted source handoff does not finish later or refund unresolved copying costs',()=>{
  for(const itemId of ['book','scroll','gold']){
    const h=fixture(),q=h.copy();h.session.start(q);h.session.advanceTo(120);
    h.session.interrupt('w','stop writing to hand off actual item','fixture:handoff-interruption');
    h.item('w','give',itemId,'friend');assert.equal(h.inventory.inspect(itemId).holder,'friend');
    h.session.advanceTo(q.duration);
    assert(!h.w.access().longBook.includes('Shatter'));assert.equal(h.inventory.inspect('scroll').alive,true);
    assert.equal(h.inventory.inspect('gold').quantity,500);assert.equal(h.session.assessment().scorable,false);
  }
});

test('one actual book cannot be registered in a second custody service on the same Session',()=>{
  const h=fixture(),duplicate=createCastingInventory({actors:[{id:'w',hands:2,canSpeak:true,sourceRef:'fixture:person'}],
    items:[{id:'book',kind:'spellbook',owner:'w',holder:'w',sourceRef:'fixture:duplicate'}],clock:h.clock,
    locate:()=>h.session.position('w').at,withinReach:()=>true,accepts:()=>true});
  assert.throws(()=>{bindCastingActor(duplicate.forActor('w'),h.w.actor);duplicate.bindSession(h.session);},
    /already has a physical inventory|another casting inventory/);
  h.perform(h.copy());assert.equal(h.w.scribing.view().history.at(-1).status,'copied');
});

test('same actual Actor cannot create a second hands ledger using different item IDs',()=>{
  const h=fixture(),before=h.w.io.snapshot(),book=h.w.scribing.view();
  const second=createCastingInventory({actors:[{id:'w',hands:2,canSpeak:true,sourceRef:'fixture:same-real-person'}],
    items:[{id:'other-occupied-hands',kind:'plain',holder:'w',held:true,hands:2,sourceRef:'fixture:two-hand-load'}],
    clock:h.clock,locate:()=>h.session.position('w').at,withinReach:()=>true,accepts:()=>true});
  assert.equal(second.forActor('w').read().freeHand,false);
  assert.throws(()=>bindCastingActor(second.forActor('w'),h.w.actor),/actual Actor already has a physical inventory; migration is unbound/);
  assert.throws(()=>second.bindSession(h.session),/unbound physical actor/);
  assert.deepEqual(h.w.io.snapshot(),before);assert.deepEqual(h.w.scribing.view(),book);
  h.perform(h.copy());assert.equal(h.inventory.inspect('gold').quantity,400);
  h.capture('second-inventory-same-actor-rejected-before-mutation');
});

test('one shared inventory still manages multiple original Actors and their real handoffs',()=>{
  const h=fixture();assert.notEqual(h.w.actor,h.friend.actor);
  h.item('w','give','book','friend');assert.equal(h.inventory.inspect('book').holder,'friend');
  assert.equal(h.inventory.forActor('friend').read().held.filter(x=>x.id==='book').length,1);
  h.item('friend','give','book','w');assert.equal(h.inventory.inspect('book').holder,'w');
  h.perform(h.copy());assert.equal(h.w.scribing.view().history.at(-1).status,'copied');
  assert.equal(h.session.assessment().scorable,true);
});

test('independent new Actors and Sessions may reuse all example IDs without sharing tickets or gold',()=>{
  const a=fixture(),b=fixture();assert.notEqual(a.w.actor,b.w.actor);assert.notEqual(a.session,b.session);
  assert.equal(a.w.actor.p.adventureActorId,b.w.actor.p.adventureActorId);
  const qa=a.copy();assert.throws(()=>b.session.start(qa),/unknown/);
  a.perform(qa);b.perform(b.copy());
  assert.equal(a.inventory.inspect('gold').quantity,400);assert.equal(b.inventory.inspect('gold').quantity,400);
  assert.equal(a.w.scribing.view().history.at(-1).status,'copied');assert.equal(b.w.scribing.view().history.at(-1).status,'copied');
});

test('an existing Party plain IO inventory cannot silently migrate to another physical service',()=>{
  const plain={read:()=>({revision:0}),allows:()=>true};
  const p=openParty({clock:()=>0,dice:new Dice(2),members:[{id:'plain-wizard',pick:'Wizard:1:0:0:0:0',inventory:plain,lastLongRestFinished:null}],
    createInformationState,bindInformation:state=>createInformationResolver({state,adapters:{now:()=>0}})});
  const [w]=p.actors,before=w.io.snapshot();
  const physical=createCastingInventory({actors:[{id:'plain-wizard',hands:2,canSpeak:true,sourceRef:'fixture:person'}],items:[],
    clock:()=>0,locate:()=>'study',withinReach:()=>true,accepts:()=>true});
  assert.throws(()=>bindCastingActor(physical.forActor('plain-wizard'),w.actor),/already has a physical inventory/);
  assert.deepEqual(w.io.snapshot(),before);
});

test('a foreign real Actor with the same ID cannot bind before or after the Session enrolled inventory',()=>{
  for(const originalFirst of [false,true]){
    const h=fixture({bindInventory:originalFirst}),original=h.w.io.snapshot();
    const second=createCastingInventory({actors:[{id:'w',hands:2,canSpeak:true,sourceRef:'fixture:same-id-other-actor'}],
      items:[{id:'foreign-held-load',kind:'plain',holder:'w',held:true,hands:2,sourceRef:'fixture:other-item'}],clock:h.clock,
      locate:()=>h.session.position('w').at,withinReach:()=>true,accepts:()=>true});
    const other=openParty({clock:h.clock,dice:new Dice(2),members:[{id:'w',pick:'Wizard:5:0:0:0:0',
      inventory:second.forActor('w'),lastLongRestFinished:null}],createInformationState,
      bindInformation:state=>createInformationResolver({state,adapters:{now:h.clock}})}).actors[0];
    assert.notEqual(other.actor,h.w.actor);assert.equal(other.id,h.w.id);
    assert.equal(h.session.ownsActorIO('w',other.io),false);
    assert.equal(h.session.ownsActorIO('w',h.w.io),true);
    const before=JSON.stringify({events:h.session.audit(),own:h.w.io.snapshot(),dice:h.dice.x});
    assert.equal(h.session.ownsActorIO('missing',undefined),false);
    assert.equal(h.session.ownsActorIO('w',{...h.w.io}),false);
    assert.equal(JSON.stringify({events:h.session.audit(),own:h.w.io.snapshot(),dice:h.dice.x}),before);
    assert.throws(()=>second.bindSession(h.session),/not the Session enrolled subject/);
    assert.deepEqual(h.w.io.snapshot(),original);
    if(!originalFirst)h.inventory.bindSession(h.session); // a foreign first attempt cannot claim the ID
    h.perform(h.copy());assert.equal(h.w.scribing.view().history.at(-1).status,'copied');
    assert.equal(h.inventory.inspect('gold').quantity,400);
    assert.throws(()=>second.bindSession(h.session),/not the Session enrolled subject/);
    h.capture('same-id-foreign-actor-rejected-original-first-'+originalFirst);
  }
});

test('authenticated held own Wizard book pays an unprepared Alarm ritual with no pouch',()=>{
  const h=fixture({level:1,spell:'Alarm',rank:1,pouch:false});h.perform(h.copy());
  const claim=h.claim('Alarm','wizard-ritual','ritual',1);assert.deepEqual(h.quotes(claim),[],'unheld book is not a focus');
  h.item('w','hold','book');const before=h.w.io.snapshot(),at=h.clock(),dice=h.dice.x,book=h.w.scribing.view();
  const q=h.quotes(claim)[0];assert(q);assert.equal(q.cost.duration,660);
  for(let i=0;i<8;i++)assert(h.quotes(claim).length);
  assert.deepEqual(h.w.io.snapshot(),before);assert.equal(h.clock(),at);assert.equal(h.dice.x,dice);assert.deepEqual(h.w.scribing.view(),book);
  h.castNow(claim);assert.deepEqual(h.w.actor.slots,before.state.slots);assert.equal(h.clock(),at+660);
  assert(!h.w.access().prepared.includes('Alarm'));h.capture('held-authenticated-own-book-focus');
});

test('Wizard book focus supports a selected M cantrip outside the book and S+M with full hands, not S-only',()=>{
  const h=fixture({level:1,spell:'Alarm',rank:1,pouch:false,handLoad:true});h.perform(h.copy());h.item('w','hold','book');
  assert.equal(h.inventory.forActor('w').read().freeHand,false);
  assert(!h.w.access().longBook.includes('Light'));assert(h.w.access().classCantrips.includes('Light'));
  assert.deepEqual(h.quotes(h.claim('Magic Missile','spellbook','slot',1)),[]);
  assert(h.quotes(h.claim('Alarm','wizard-ritual','ritual',1)).length,'S and M may use the book hand');
  const light=h.claim('Light','class-cantrip','cantrip',0),slots=h.w.actor.slots.slice();
  assert(h.quotes(light).length);h.castNow(light);assert.deepEqual(h.w.actor.slots,slots);
  assert(!h.w.access().longBook.includes('Light'));h.capture('class-cantrip-held-book-focus');
});

test('book focus does not waive expensive or consumed materials',()=>{
  const identify=fixture({level:1,spell:'Identify',rank:1,pouch:false});identify.perform(identify.copy());identify.item('w','hold','book');
  assert.deepEqual(identify.quotes(identify.claim('Identify','wizard-ritual','ritual',1)),[],'100 GP pearl is still required');
  const glyph=fixture({spell:'Glyph of Warding',rank:3,pouch:false});glyph.perform(glyph.copy());glyph.item('w','hold','book');
  const e=glyph.rest('short');glyph.w.prepare(e,glyph.w.access().ordinaryPrepared.map((n,i)=>i===0?'Glyph of Warding':n));
  assert.deepEqual(glyph.quotes(glyph.claim('Glyph of Warding','spellbook','slot',3)),[],'200 GP consumed diamond is still required');
});

test('stowing or giving the actual book invalidates old focus tickets and does not authorize its recipient',()=>{
  const h=fixture({level:1,spell:'Alarm',rank:1,pouch:false});h.perform(h.copy());h.item('w','hold','book');
  const c=h.claim('Alarm','wizard-ritual','ritual',1),s=h.w.io.snapshot(),q=h.quotes(c)[0];assert(q);
  h.item('w','stow','book');assert.deepEqual(h.quotes(c),[]);assert.equal(h.w.io.commit({claim:c},{...q,expectedVersion:s.version}),false);
  h.item('w','hold','book');const s2=h.w.io.snapshot(),q2=h.quotes(c)[0];assert(q2);
  h.item('w','give','book','friend');assert.deepEqual(h.quotes(c),[]);
  assert.equal(h.w.io.commit({claim:c},{...q2,expectedVersion:s2.version}),false);
  const g=h.friend.sourceInventory.find(g=>g.resource==='Light'&&g.basis==='class-cantrip');assert(g);
  assert.deepEqual(h.friend.io.enumerate({claim:{spell:'Light',grantId:g.grantId,route:'cantrip',rank:0}},h.friend.io.snapshot()),[]);
  assert.equal(h.inventory.inspect('book').owner,'w');assert.equal(h.inventory.inspect('book').holder,'friend');
});

process.on('exit',()=>{if(evidencePath)writeFileSync(evidencePath,JSON.stringify(traces,null,2)+'\n');});
