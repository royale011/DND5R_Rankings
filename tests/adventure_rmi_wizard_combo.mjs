// Compatibility of actual source qualification, custody, payment and rest.
// This quiet mixed-level fixture binds no spell targets/effects or task score.
import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {writeFileSync} from 'node:fs';
const [dir,traceFile]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const [{openParty},{Dice,Actor},{createCastingInventory},{AdventureSession},{registerOwnTurns},information]=await Promise.all(
  ['party_source','native','casting_inventory','combo-session','combo-own-turns','information'].map(load));
const W='Wizard',A='Artificer',WAND='Wand of Magic Missiles|XDMG',traces=[];

function fixture(){
  let session,party;const dice=new Dice(2),clock=()=>session?.now??0,locate=id=>session?.position(id).at??'bench';
  const inventory=createCastingInventory({clock,locate,
    actors:[W,A].map(id=>({id,hands:2,canSpeak:true,wearingArmor:id===A,sourceRef:'fixture:declared-physical-person'})),
    items:[{id:'book',kind:'spellbook',owner:W,holder:W,sourceRef:'fixture:actual-initial-source-spellbook'},
      {id:'tools',kind:'plain',uid:"Tinker's Tools|XPHB",holder:A,sourceRef:'fixture:actual-existing-tools'},
      {id:'shield',kind:'plain',uid:'Shield|XPHB',shield:true,held:true,holder:A,sourceRef:'fixture:original-artificer-shield'}],
    withinReach:({actorId,at})=>locate(actorId)==='bench'&&at==='bench', // all bench occupants within 5 feet
    accepts:id=>{const m=party?.actors.find(m=>m.id===id);return !!m&&!m.actor.dead&&m.actor.hp>0&&!m.actor.incapacitated;}});
  party=openParty({clock,dice,members:[
    {id:W,pick:'Wizard:20:0:0:0:0',inventory:inventory.forActor(W),lastLongRestFinished:null,
      scribing:{bookId:'book',workZone:'bench',sourceRef:'fixture:quiet-owned-book'}},
    {id:A,pick:'Artificer:6:0:0:0:0',inventory:inventory.forActor(A),lastLongRestFinished:null}],
    createInformationState:information.createInformationState,
    bindInformation:state=>information.createInformationResolver({state,adapters:{now:clock}})});
  const people=new Map(party.actors.map(m=>[m.id,m])),w=people.get(W),a=people.get(A),world=party.rmiWorlds[0];
  assert.equal(party.rmiWorlds.length,1);assert.equal(world.people.size,2);
  for(const m of people.values()){
    assert(m.actor instanceof Actor);
    const original=Object.getOwnPropertyDescriptor(m.actor,'incapacitated');
    assert(!original||original.configurable&&original.value===false);
    // Same bounded physical sleep provider as the RMI workshop. No unrelated
    // state cause, revival or general condition engine is asserted here.
    Object.defineProperty(m.actor,'incapacitated',{enumerable:true,configurable:false,
      get:()=>party.rests.state(m.id).active?.activity==='sleep'});
  }
  const turns=registerOwnTurns(party),usedInteraction=new Map();
  const meta={edition:party.edition,sourceRef:world.rules.casting.ref.sourceId,testRefs:['tests/adventure_rmi_wizard_combo.mjs']};
  const cast={...meta,id:'combo:cast',propose:()=>[],precheck(o,d){
    assert(!party.rests.state(o.actorId).active,'active casting during a rest is outside this fixture');
    return people.get(o.actorId).io.plan(o,d);
  },begin:()=>({ok:true}),resolve:()=>({ok:true,information:[{sourceRef:meta.sourceRef,
    scope:'Original IO payment and occupied interval only; no target or spell effect is bound.'}]})};
  const rmiPayment={...meta,id:'combo:rmi-payment',propose:()=>[],precheck(o,d){
    assert(!party.rests.state(o.actorId).active);
    const m=people.get(o.actorId),claim={rmi:d.operation,itemId:d.itemId,...(d.operation==='cast'?{charges:d.charges}:{rank:d.rank})};
    const q=m.io.enumerate({actorId:m.id,claim},m.io.snapshot())[0];assert(q,'no current actual RMI payment');
    return {channel:q.cost.channel,duration:q.cost.duration,payment:{timing:'start',claim}};
  },begin:()=>({ok:true}),resolve:ctx=>({ok:true,apply:true}),apply(ctx){
    if(ctx.phase==='resolve'&&ctx.attempt.operation==='cast')assert.equal(world.paid(ctx.actionId)?.actorId,ctx.actorId);
  }}; // no darts, damage or other target effect is claimed
  const originalAC=a.actor.p.ac,shieldAC=world.rules.shield.row.ac;
  assert.equal(originalAC,18);assert.equal(shieldAC,2);
  const itemAdapters=inventory.adapters({...meta,sourceRef:turns.evidence.rules.yourTurn.sourceId,
    timing({actorId,kind,itemId}){
      const rest=party.rests.state(actorId).active;
      if(rest){assert(rest.kind==='long'&&rest.activity==='light'&&actorId===A&&itemId==='tools'&&['hold','stow'].includes(kind));
        return {channel:'free',duration:0};}
      const turn=session.currentTurn(actorId);assert(turn,'real own-turn for ordinary item interaction');
      if(itemId==='shield'){assert(actorId===A&&['hold','stow'].includes(kind));return {channel:'main',duration:6};}
      return usedInteraction.get(actorId)===turn.id?{channel:'main',duration:6}:{channel:'free',duration:0};
    }}).map(adapter=>({...adapter,begin:()=>({ok:true,apply:true}),apply(ctx,decision){
      if(ctx.phase==='begin'){const turn=session.currentTurn(ctx.actorId);if(turn&&ctx.plan.channel==='free')usedInteraction.set(ctx.actorId,turn.id);return;}
      adapter.apply(ctx,decision);
      if(ctx.attempt.itemId==='shield')a.actor.p.ac=originalAC-shieldAC+(inventory.inspect('shield').held?shieldAC:0);
    }}));
  session=new AdventureSession({actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'bench'})),
    sourceSnapshot:party.sourceSnapshot,turnAuthority:turns,mechanismEvents:()=>world.drain(),
    zones:[{id:'bench',sourceRef:'fixture:quiet-five-foot-bench'}],knowledgeView:()=>[],geometry:{sense:()=>[]},
    adapters:[world.adapter,cast,rmiPayment,...itemAdapters]});
  inventory.bindSession(session);
  session.schedule(world.configureCalendar({origin:21600,period:86400,sourceRef:'fixture:explicit-workshop-dawn'}));
  const own=id=>{if(!session.currentTurn(id)){const at=session.nextOwnTurnAt(id);session.scheduleOwnTurn({actorId:id,at,sourceRef:'fixture:actual-six-second-own-turn'});session.advanceTo(at);}return session.currentTurn(id);};
  const close=id=>{const turn=session.currentTurn(id);if(turn)session.advanceTo(turn.at+6);};
  const run=(id,d)=>{const q=session.quotes(id,d)[0];assert(q);const actionId=session.start(q);session.advanceTo(clock()+q.duration);return actionId;};
  const item=(id,kind,itemId,to)=>{if(!party.rests.state(id).active)own(id);return run(id,{adapterId:'inventory:'+kind,itemId,...(to?{to}:{})});};
  const claim=(id,spell,basis,route,rank)=>{const g=people.get(id).sourceInventory.find(g=>g.resource===spell&&g.basis===basis);assert(g,spell+'/'+basis);return {spell,grantId:g.grantId,route,rank};};
  const quotes=(id,c)=>people.get(id).io.enumerate({claim:c},people.get(id).io.snapshot());
  const castNow=(id,c)=>{own(id);return run(id,{adapterId:'combo:cast',...c});};
  const payment=(id,operation,itemId,n)=>{own(id);return run(id,{adapterId:'combo:rmi-payment',operation,itemId,...(operation==='cast'?{charges:n}:{rank:n})});};
  const snapshot=()=>JSON.stringify({now:clock(),dice:dice.x,actors:party.actors.map(m=>m.io.snapshot()),
    stock:world.inspect(),items:inventory.history(),rests:party.rests.history(),session:session.audit()});
  return {party,session,inventory,world,people,w,a,clock,own,close,item,claim,quotes,castNow,payment,snapshot};
}

test('same actual Wizard20/Artificer6 party: one shared LR interval, independent windows and original payment/focus',()=>{
  const h=fixture(),{w,a,party,session,inventory,world}=h,identities=[w.actor,a.actor];
  const initialSlots=[w.actor.slots.slice(),a.actor.slots.slice()],initialBook=[...w.access().longBook];
  assert.equal(initialBook.length,44);assert.equal(w.access().ordinaryPrepared.length,25);
  assert.equal(a.rmi.view().knownPlans.length,5);assert.equal(w.rmi.create,undefined);assert.equal(a.wizardHigh,undefined);
  assert.deepEqual([...a.actor.p.gear],[]);assert(!a.actor.prepared.has('Magic Missile'));
  assert.equal(world.people.get(W).actor,w.actor);assert.equal(world.people.get(A).actor,a.actor);
  const fire=h.claim(W,'Fireball','signature-spells','free',3),glyph=h.claim(W,'Glyph of Warding','signature-spells','free',3);
  const cure=h.claim(A,'Cure Wounds','class-list','slot',1);
  assert.deepEqual(h.quotes(W,fire),[]);h.item(W,'hold','book');h.castNow(W,fire);assert.deepEqual(h.quotes(W,fire),[]);
  h.castNow(W,h.claim(W,'Magic Missile','spellbook','slot',1));assert.equal(w.actor.slots[0],initialSlots[0][0]-1);
  h.item(A,'hold','tools');h.castNow(A,cure);assert.equal(a.actor.slots[0],initialSlots[1][0]-1);
  for(const id of [W,A])for(const item of inventory.forActor(id).read().held)h.item(id,'stow',item.id);
  h.close(W);h.close(A);assert.equal(a.actor.p.ac,16);
  const start=h.clock();party.rests.begin(W,'long');party.rests.begin(A,'long');
  assert(w.actor.incapacitated&&a.actor.incapacitated);
  const beforeSleepQuery=h.snapshot();assert.deepEqual(h.quotes(A,cure),[]);assert.equal(h.snapshot(),beforeSleepQuery);
  session.advanceTo(start+21600);party.rests.activity(W,'light');party.rests.activity(A,'light');
  assert(!w.actor.incapacitated&&!a.actor.incapacitated);h.item(A,'hold','tools');
  session.advanceTo(start+28800);
  const ew=party.rests.apply(party.rests.finish(W).recovery).event;
  const ea=party.rests.apply(party.rests.finish(A).recovery).event;
  assert.equal(ew.at,ea.at);assert.equal(ew.at,start+28800);assert.notEqual(ew.id,ea.id);
  assert.deepEqual(w.actor.slots,initialSlots[0]);assert.deepEqual(a.actor.slots,initialSlots[1]);
  assert(w.wizardHigh.view().signature.every(x=>x.remaining===1));
  const beforeForeign=h.snapshot();
  assert.throws(()=>w.wizardHigh.replaceMastery(ea,'Scorching Ray|XPHB','Web|XPHB'));
  assert.throws(()=>a.rmi.create(ew,[WAND]));assert.throws(()=>a.rmi.create({...ea},[WAND]));
  assert.equal(h.snapshot(),beforeForeign);
  const [wand]=a.rmi.create(ea,[WAND]).created;
  w.wizardHigh.replaceMastery(ew,'Scorching Ray|XPHB','Web|XPHB');
  w.prepare(ew,[...w.access().ordinaryPrepared,'Scorching Ray']);
  a.prepare(ea,[...a.access().ordinaryPrepared]);
  w.replaceCantrip(ew,'Fire Bolt|XPHB','Prestidigitation|XPHB');
  assert.equal(w.access().ordinaryPrepared.length,25);assert.equal(w.access().preparationVacancies,0);
  assert.deepEqual(w.access().longBook,initialBook);assert(w.access().classCantrips.includes('Prestidigitation'));
  assert(w.actor.prepared.has('Web')&&w.actor.prepared.has('Scorching Ray'));
  assert(!a.actor.prepared.has('Magic Missile'));assert(!w.actor.prepared.has('Cure Wounds'));
  assert.equal(inventory.inspect(wand).holder,null);assert.equal(inventory.inspect(wand).rmi.charges,7);
  assert.equal(inventory.inspect(wand).rmi.creatorId,A);assert.equal(inventory.inspect('book').owner,W);
  const beforeReplay=h.snapshot();assert.throws(()=>a.rmi.create(ea,['Alchemy Jug|XDMG']));
  assert.throws(()=>w.wizardHigh.replaceMastery(ew,'Magic Missile|XPHB','Chromatic Orb|XPHB'));
  assert.equal(h.snapshot(),beforeReplay);
  h.item(A,'stow','tools');h.item(A,'take',wand);assert(inventory.inspect(wand).held);
  h.item(W,'hold','book');
  const web=h.claim(W,'Web','spell-mastery','mastery',2);
  assert(h.quotes(W,web).length);assert(h.quotes(W,fire).length);assert.deepEqual(h.quotes(W,glyph),[],'costly consumed M still required');
  assert(h.quotes(A,cure).length,'actual own RMI Wand is the Artificer focus');
  const pure=h.snapshot();for(let i=0;i<5;i++){h.quotes(W,web);h.quotes(A,cure);}assert.equal(h.snapshot(),pure);
  const slotsW=w.actor.slots.slice(),slotsA=a.actor.slots.slice();
  h.castNow(W,web);h.castNow(W,fire);assert.deepEqual(w.actor.slots,slotsW);assert.deepEqual(a.actor.slots,slotsA);
  assert.deepEqual(h.quotes(W,fire),[]);assert(h.quotes(W,web).length);
  h.payment(A,'cast',wand,3);assert.equal(inventory.inspect(wand).rmi.charges,4);assert.deepEqual(a.actor.slots,slotsA);
  h.payment(A,'charge',wand,1);assert.equal(inventory.inspect(wand).rmi.charges,5);assert.equal(a.actor.slots[0],slotsA[0]-1);
  assert.equal(a.actor.slotTurn,false);assert.deepEqual(w.actor.slots,slotsW);
  h.castNow(A,cure);assert.equal(a.actor.slots[0],slotsA[0]-2);assert.deepEqual(w.actor.slots,slotsW);
  h.own(A);const staleClaim={rmi:'cast',itemId:wand,charges:1},oldSnapshot=a.io.snapshot(),oldTicket=a.io.enumerate({claim:staleClaim},oldSnapshot)[0];assert(oldTicket);
  h.item(A,'give',wand,W);const beforeStale=h.snapshot();
  assert.equal(a.io.commit({claim:staleClaim},{...oldTicket,expectedVersion:oldSnapshot.version,actionId:'stale-handoff'}),false);
  assert.equal(h.snapshot(),beforeStale);assert.equal(inventory.inspect(wand).holder,W);assert.equal(inventory.inspect(wand).rmi.charges,5);
  h.item(W,'stow','book');assert(inventory.inspect(wand).held);assert.deepEqual(h.quotes(W,web),[],'borrowed RMI wand is not this Wizard book authority');
  h.item(W,'give','book',A);assert(inventory.inspect('book').held);assert.deepEqual(h.quotes(A,cure),[],'borrowed Wizard book is not EFA Tools Required');
  const wizardBeforeItem=w.actor.slots.slice(),signatureBeforeItem=w.wizardHigh.view().signature;
  h.payment(W,'cast',wand,1);assert.equal(inventory.inspect(wand).rmi.charges,4);
  assert.deepEqual(w.actor.slots,wizardBeforeItem);assert.deepEqual(w.wizardHigh.view().signature,signatureBeforeItem);
  h.item(A,'give','book',W);assert(h.quotes(W,web).length);
  h.item(W,'give',wand,A);assert(h.quotes(A,cure).length);
  assert.equal(party.actors[0].actor,identities[0]);assert.equal(party.actors[1].actor,identities[1]);
  assert.equal(world.inspect().items.filter(x=>x.id===wand).length,1);
  assert.deepEqual(session.assessment().executionFaults,[]);
  traces.push({scope:'original source payments, custody and completed rest; no target effects or ranking',
    restStart:start,restEnd:ew.at,wizardReceipt:ew,artificerReceipt:ea,
    actors:party.actors.map(m=>({id:m.id,selection:m.selection,state:m.io.snapshot(),access:m.access(),sourceInventory:m.sourceInventory})),
    wizardHigh:w.wizardHigh.view(),rmi:world.inspect(),inventoryHistory:inventory.history(),rests:party.rests.history(),audit:session.audit(),assessment:session.assessment()});
});
process.on('exit',()=>{if(traceFile)writeFileSync(traceFile,JSON.stringify(traces,null,2)+'\n');});
