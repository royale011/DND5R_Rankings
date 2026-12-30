import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {writeFileSync} from 'node:fs';
const [dir,traceFile]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const [{openParty},{Actor,Dice},{createCastingInventory},{AdventureSession},info,{bindArrowAmmunition}]=await Promise.all(
  ['party_source','native','casting_inventory','session_core','information','ammunition'].map(load));
const ref='fixture:ordinary-arrow-quantity-boundary',traces=[];

function setup({quantity=3,unit='Arrow|XPHB',arrows=true}={}){
  let session,party;const clock=()=>session?.now??0,dice=new Dice(71),locate=id=>session?.position(id).at??'camp';
  const speaking={r:true,t:true,w:true};
  const inventory=createCastingInventory({clock,locate,withinReach:({actorId,at})=>locate(actorId)===at,
    accepts:id=>{const a=party?.actors.find(x=>x.id===id)?.actor;return !!a&&a.hp>0&&!a.dead&&!a.special?.incapacitated;},
    canSpeakAt:id=>speaking[id],actors:['r','t','w'].map(id=>({id,hands:2,canSpeak:true,wearingArmor:false,sourceRef:ref+'#body'})),
    items:[...(arrows?[{id:'arrows',kind:'plain',uid:'Arrows (20)|XPHB',quantity,quantityUnit:unit,holder:'r',held:false,sourceRef:ref+'#explicit-remaining-pieces-from-one-pack'}]:[]),
      {id:'quiver',kind:'plain',uid:'Quiver|XPHB',holder:'r',sourceRef:ref+'#owned-quiver'},
      {id:'kit',kind:'plain',uid:"Healer's Kit|XPHB",quantity:1,uses:10,holder:'r',sourceRef:ref+'#owned-kit'},
      {id:'material',kind:'material',uid:'Arrow|XPHB',quantityUnit:'Arrow|XPHB',quantity:5,componentText:'test only material',holder:'r',sourceRef:ref+'#not-ordinary-ammunition'},
      {id:'pouch',kind:'component-pouch',holder:'w',sourceRef:ref+'#owned-components'}]});
  party=openParty({clock,dice,members:[{id:'r',pick:'Rogue:1:0:0:0:0',inventory:inventory.forActor('r'),lastLongRestFinished:null},
    {id:'t',pick:'Warlock:1:0:0:0:0',inventory:inventory.forActor('t'),lastLongRestFinished:null},
    {id:'w',pick:'Wizard:1:0:0:0:0',inventory:inventory.forActor('w'),lastLongRestFinished:null}],
    createInformationState:info.createInformationState,bindInformation:state=>info.createInformationResolver({state,adapters:{now:clock}})});
  const [r,t,w]=party.actors,meta={edition:party.edition,sourceRef:ref,testRefs:['tests/adventure_ammunition.mjs']};
  let ammo;const completions=[];
  const consume={...meta,id:'test:quantity-consumer',
    propose:o=>o.actorId==='r'&&ammo.r.view().quantity>0?[{itemId:'arrows',quantity:1}]:[],
    precheck:()=>({channel:'main',duration:6,payment:null}),
    begin(ctx){const q=ammo[ctx.actorId].quote(ctx.attempt);return q.status==='quoted'?{ok:true,apply:true}:{ok:false,reason:q.reason};},
    apply(ctx){
      assert.equal(ctx.phase,'begin');
      const q=ammo[ctx.actorId].quote(ctx.attempt),paid=ammo[ctx.actorId].commit(q.ticket);assert.equal(paid.status,'paid');
      completions.push({actionId:ctx.actionId,receipt:paid.receipt});
    },resolve:()=>({ok:true})};
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'camp'})),
    zones:[{id:'camp',sourceRef:ref+'#zone'}],adapters:[consume,...inventory.adapters({...meta,timing:()=>({channel:'main',duration:6})})],
    knowledgeView:()=>[],geometry:{sense:()=>[]}});inventory.bindSession(session);
  ammo=Object.fromEntries(party.actors.map(m=>[m.id,bindArrowAmmunition({inventory:inventory.forActor(m.id),actor:m.actor,session,catalog:party.catalog})]));
  const act=(id,adapterId,fields={})=>{const q=session.quotes(id,{adapterId,...fields})[0];assert(q);session.start(q);session.advanceTo(clock()+q.duration);};
  const quote=(id='r',quantity=1,itemId='arrows')=>ammo[id].quote({itemId,quantity});
  const snapshot=()=>JSON.stringify({actors:party.actors.map(m=>m.io.snapshot()),items:['arrows','quiver','kit','material','pouch'].map(id=>inventory.inspect(id)),history:inventory.history(),now:clock(),assessment:session.assessment()});
  const capture=label=>traces.push({label,at:clock(),views:Object.fromEntries(Object.entries(ammo).map(([id,p])=>[id,p.view()])),
    history:inventory.history(),assessment:session.assessment(),completions});
  return {party,r,t,w,inventory,session,ammo,act,quote,snapshot,capture,clock,dice,speaking,completions};
}

test('real original Actor/IO payment spends one arrow, changes current IO version, and preserves other actual resources',()=>{
  const h=setup(),actor=h.r.actor,io=h.r.io;assert(actor instanceof Actor);assert(h.session.ownsActorIO('r',io));
  const before=io.snapshot(),other=h.t.io.snapshot().state;
  const q=h.quote();assert.equal(q.status,'quoted');assert(Object.isFrozen(q.ticket));
  const result=h.ammo.r.commit(q.ticket);assert.equal(result.status,'paid');
  assert.equal(h.inventory.inspect('arrows').quantity,2);assert.equal(result.receipt.before,3);assert.equal(result.receipt.after,2);
  assert.equal(result.receipt.originZone,'camp');assert.equal(result.receipt.unit,'Arrow|XPHB');
  const after=io.snapshot();assert.notEqual(after.version,before.version);
  const {inventory:a,...afterResources}=after.state,{inventory:b,...beforeResources}=before.state;
  assert.deepEqual(afterResources,beforeResources);
  assert.deepEqual(h.t.io.snapshot().state,other);assert.equal(h.r.actor,actor);assert.equal(h.r.io,io);
  assert.equal(h.ammo.r.receipts().length,1);h.capture('real-single-arrow-resource-payment');
});

test('quotes/readings have no state/time effect; copied, serialized and repeated tickets cannot pay again',()=>{
  const h=setup(),before=h.snapshot(),q=h.quote();
  for(let i=0;i<5;i++){h.ammo.r.view();h.ammo.r.receipts();h.quote();}
  assert.equal(h.snapshot(),before);
  for(const fake of [{...q.ticket},JSON.parse(JSON.stringify(q.ticket)),{},null]){
    assert.equal(h.ammo.r.commit(fake).status,'rejected');assert.equal(h.snapshot(),before);
  }
  assert.equal(h.ammo.r.commit(q.ticket).status,'paid');const paid=h.snapshot();
  assert.equal(h.ammo.r.commit(q.ticket).reason,'quantity-ticket-already-used');assert.equal(h.snapshot(),paid);
  assert.equal(h.ammo.r.commit(h.ammo.r.receipts()[0]).status,'rejected');assert.equal(h.snapshot(),paid);
});

test('invalid quantities and insufficient current stock refuse atomically without an execution fault',()=>{
  const h=setup();
  for(const n of [0,-1,0.5,NaN,Infinity,Number.MAX_SAFE_INTEGER+1,'1',undefined]){
    const before=h.snapshot();assert.equal(h.ammo.r.quote({itemId:'arrows',quantity:n}).status,'invalid');assert.equal(h.snapshot(),before);
  }
  const before=h.snapshot(),q=h.quote('r',4);assert.equal(q.status,'unavailable');assert.equal(q.available,3);assert.equal(h.snapshot(),before);
  assert.equal(h.session.assessment().scorable,true);
});

test('two same-clock quotes share the actual stack; first payment invalidates the second',()=>{
  const h=setup({quantity:2}),q1=h.quote(),q2=h.quote();
  assert.equal(h.ammo.r.commit(q1.ticket).status,'paid');const before=h.snapshot();
  assert.equal(h.ammo.r.commit(q2.ticket).reason,'stale-inventory-version');assert.equal(h.snapshot(),before);
  assert.equal(h.ammo.r.commit(h.quote().ticket).status,'paid');assert.equal(h.ammo.r.view().quantity,0);
});

test('real Session action sequence reaches zero visibly; no free restock and no zero-ammo fault',()=>{
  const h=setup({quantity:2});
  for(let n=2;n>0;n--){
    const a=h.session.view('r').attempts.find(x=>x.adapterId==='test:quantity-consumer');assert(a);
    h.act('r',a.adapterId,a);assert.equal(h.ammo.r.view().quantity,n-1);
  }
  assert.equal(h.clock(),12);assert.equal(h.completions.length,2);
  assert(!h.session.view('r').attempts.some(x=>x.adapterId==='test:quantity-consumer'));
  const before=h.snapshot();assert.deepEqual(h.quote(),{status:'unavailable',reason:'insufficient-quantity',available:0});assert.equal(h.snapshot(),before);
  assert.equal(h.inventory.inspect('arrows').quantity,0);assert.equal(h.inventory.inspect('arrows').readyStockExhausted,true);
  assert.equal(h.ammo.r.recovery.status,'unbound');assert.equal(h.session.assessment().scorable,true);
  const spent=h.ammo.r.receipts().reduce((n,x)=>n+x.quantity,0);assert.equal(spent,2);
  h.session.advanceTo(72);assert.equal(h.ammo.r.view().quantity,0);assert.equal(h.ammo.r.receipts().length,2);
  h.capture('actual-session-zero-resource-normal-unavailable');
});

test('same-clock Actor change or advancing the true Session clock invalidates a quote without any payment',()=>{
  for(const change of [h=>h.session.advanceTo(1),h=>h.r.actor.hit(1,h.dice,true)]){
    const h=setup(),q=h.quote();change(h);const before=h.snapshot();
    assert.equal(h.ammo.r.commit(q.ticket).status,'rejected');assert.equal(h.snapshot(),before);
  }
});

test('same stack actually transfers between actors; the old payer and old ticket lose access',()=>{
  const h=setup(),q=h.quote();h.act('r','inventory:give',{itemId:'arrows',to:'t'});
  assert.equal(h.inventory.inspect('arrows').holder,'t');assert.equal(h.ammo.r.view().quantity,0);assert.equal(h.ammo.t.view().quantity,3);
  const before=h.snapshot();assert.equal(h.ammo.r.commit(q.ticket).status,'rejected');assert.equal(h.quote().status,'unavailable');assert.equal(h.snapshot(),before);
  assert.equal(h.ammo.t.commit(h.quote('t').ticket).status,'paid');assert.equal(h.inventory.inspect('arrows').quantity,2);
  assert.equal(h.ammo.r.receipts().length,0);assert.equal(h.ammo.t.receipts().length,1);h.capture('one-stock-transferred-not-cloned');
});

test('forged inventory/Actor/Session and another actor ticket cannot authorize payment',()=>{
  const h=setup(),common={inventory:h.inventory.forActor('r'),actor:h.r.actor,session:h.session,catalog:h.party.catalog};
  assert.throws(()=>bindArrowAmmunition({...common,inventory:{...common.inventory}}),/actual inventory/);
  assert.throws(()=>bindArrowAmmunition({...common,actor:h.t.actor}),/actual inventory/);
  assert.throws(()=>bindArrowAmmunition({...common,session:{}}),/same bound Session/);
  assert.throws(()=>bindArrowAmmunition({...common,catalog:{}}),/source catalogue/);
  const before=h.snapshot(),q=h.quote();assert.equal(h.ammo.t.commit(q.ticket).status,'rejected');assert.equal(h.snapshot(),before);
});

test('no ordinary stack is known zero; an unqualified unit is a gap, not twenty packs or silent free arrows',()=>{
  const empty=setup({arrows:false});assert.equal(empty.ammo.r.view().quantity,0);assert.equal(empty.quote().status,'unavailable');
  const bad=setup({unit:null}),before=bad.snapshot();assert.equal(bad.ammo.r.view().status,'gap');assert.equal(bad.quote().status,'gap');assert.equal(bad.snapshot(),before);
});

test('kit uses, materials and arbitrary items are not authorized; ammunition payment does not require speech',()=>{
  const h=setup(),before=h.snapshot();
  for(const id of ['kit','material','quiver'])assert.equal(h.quote('r',1,id).status,'gap');
  assert.equal(h.snapshot(),before);assert.equal(h.inventory.inspect('kit').uses,10);assert.equal(h.inventory.inspect('kit').quantity,1);
  h.speaking.r=false;assert.equal(h.ammo.r.commit(h.quote().ticket).status,'paid');
  assert.equal(h.inventory.inspect('material').quantity,5);assert.equal(h.inventory.inspect('kit').uses,10);
});

test('old native spell ticket notices actual inventory payment; refreshed source spell IO still works',()=>{
  const h=setup(),m=h.w,g=m.sourceInventory.find(x=>x.resource==='Light'&&x.basis==='class-cantrip');assert(g);
  const claim={spell:'Light',grantId:g.grantId,route:'cantrip'},snap=m.io.snapshot(),q=m.io.enumerate({claim},snap)[0];assert(q);
  assert.equal(h.ammo.r.commit(h.quote().ticket).status,'paid');
  assert.equal(m.io.commit({claim},{...q,expectedVersion:snap.version}),false);
  const current=m.io.snapshot(),q2=m.io.enumerate({claim},current)[0];assert(q2);
  assert.equal(m.io.commit({claim},{...q2,expectedVersion:current.version}),true);
  assert.equal(h.inventory.inspect('arrows').quantity,2);assert.equal(h.ammo.r.receipts().length,1);h.capture('quantity-and-native-spell-io-share-version');
});

test('another actual actor spends arrows without retiring a real rested Tome or granting its materials to the archer',()=>{
  const h=setup();h.party.rests.begin('t','short');h.session.advanceTo(3600);
  const event=h.party.rests.apply(h.party.rests.finish('t').recovery).event;
  const made=h.t.tome.conjure(event,{cantrips:['Guidance|XPHB','Light|XPHB','Mending|XPHB'],rituals:['Find Familiar|XPHB','Detect Magic|XPHB']});
  assert.equal(h.inventory.inspect(made.bookId).holder,'t');
  const slots=h.t.actor.slots.slice();assert.equal(h.ammo.r.commit(h.quote().ticket).status,'paid');
  assert.equal(h.t.tome.view().book.id,made.bookId);assert.equal(h.t.tome.view().book.onPerson,true);assert.equal(h.inventory.inspect(made.bookId).alive,true);
  const grant=h.t.sourceInventory.find(g=>g.resource==='Light'&&g.basis==='pact-tome');assert(grant);
  const claim={spell:'Light',grantId:grant.grantId,route:'cantrip'},snap=h.t.io.snapshot(),q=h.t.io.enumerate({claim},snap)[0];assert(q);
  assert.equal(h.t.io.commit({claim},{...q,expectedVersion:snap.version}),true);assert.deepEqual(h.t.actor.slots,slots);
  assert(!h.r.actor.prepared.has('Light'));assert.equal(h.ammo.r.receipts().length,1);h.capture('real-rested-tome-remains-on-person');
});

process.on('exit',()=>{if(traceFile)writeFileSync(traceFile,JSON.stringify(traces,null,2)+'\n');});
